import { clamp, smooth, type Craft, type Pose } from "./flightMath";

/**
 * A ship as a body with mass (T-0904, `docs/plans/battle-flight.md`): it has a speed and a turn rate,
 * and only its thrusters - or a hit - change them. Everything a ship does in a battle is an `Order`
 * (hold a place, follow a course, burn away); the body carries it out with the limited thrust of its
 * hull class. Thrust, coast, counter-thrust, the angle of the hull and the plumes all follow from
 * that, and so does the way back after a hit: nothing here is an easing curve.
 *
 * Pure in time: the same orders and the same start give the same flight. `flightDirector.ts` samples it.
 */

/** Accelerations in px/s², speeds in px/s, angles in rad; for a field `FIELD` px wide (`scaleFor`). */
export type Hull = {
  /** Main drive, bow thrusters, side thrusters. */
  thrust: number;
  brake: number;
  slide: number;
  /** Cruising speed of an order without a speed of its own. */
  top: number;
  /** How quickly the helm answers (1/s): the heavier, the later. */
  helm: number;
  /** The bow leans into a sideways move by up to `lean`, reached at the speed `leanAt`. */
  lean: number;
  leanAt: number;
  /** Turning: thrust (rad/s²) and top rate (rad/s). */
  spin: number;
  turn: number;
  /** A hit: the speed it gives the hull, the turn rate, and how long until the thrusters answer (ms). */
  push: number;
  twist: number;
  stun: number;
  /** Retreat: how many times its thrust it burns to get away. */
  flee: number;
};

const deg = Math.PI / 180;
const CAPITAL_HULL: Hull = {
  thrust: 46, brake: 34, slide: 24, top: 60, helm: 2.4,
  lean: 8 * deg, leanAt: 26, spin: 0.3, turn: 0.16,
  push: 17, twist: 0.09, stun: 620, flee: 8,
};
const HULLS: Record<string, Hull> = {
  ff: {
    thrust: 950, brake: 900, slide: 1500, top: 210, helm: 9,
    lean: 20 * deg, leanAt: 150, spin: 18, turn: 3.2,
    push: 320, twist: 3.4, stun: 260, flee: 1,
  },
  dd: {
    thrust: 190, brake: 150, slide: 120, top: 120, helm: 4.6,
    lean: 28 * deg, leanAt: 62, spin: 2.6, turn: 1.1,
    push: 80, twist: 0.7, stun: 380, flee: 3,
  },
  ca: {
    thrust: 140, brake: 105, slide: 84, top: 98, helm: 3.8,
    lean: 25 * deg, leanAt: 54, spin: 1.7, turn: 0.8,
    push: 48, twist: 0.42, stun: 420, flee: 3.4,
  },
  ws: { ...CAPITAL_HULL, thrust: 26, brake: 20, slide: 16, top: 40, lean: 0, push: 6, twist: 0, stun: 800, flee: 3.4 },
};
/** Every other hull is a capital ship: dreadnought, carrier, flagship, the Tyrant's Lament. */
export const hullOf = (c: Pick<Craft, "asyncId">): Hull => HULLS[c.asyncId] ?? CAPITAL_HULL;

/** Field width the numbers above are for; a smaller screen flies shorter ways in the same time. */
const FIELD = 2400;
export const scaleFor = (width: number) => clamp(width / FIELD, 0.55, 1.1);

/** What the ship is told at one moment, in its own frame (`flightMath.ts`). */
export type Order = Pose & {
  /** The place moves: its speed and acceleration, so the ship stays on it instead of chasing it. */
  vf?: number;
  vl?: number;
  af?: number;
  al?: number;
  /** Share of the thrust the ship may use: 0.3 on station, more when it has to hurry. */
  power?: number;
  /** Speed limit (px/s, not scaled); the hull's own by default. */
  top?: number;
  /** Where the bow points (rad, 0 = the enemy, positive = down the screen); default: it leans into the move. */
  nose?: number;
  /** The course bends: its turn rate (rad/s), so the bow stays on it instead of chasing it. */
  bend?: number;
  /** Burn this way (rad) at full thrust instead of going to a place: retreat. */
  burn?: number;
};
/** The order of a ship at the time `t` (ms). */
export type Orders = (t: number) => Order;

/** The ship at one moment: place, speed (px/s), angle, turn rate, and what its thrusters do (-1..1). */
export type State = Pose & {
  vf: number;
  vl: number;
  /** Angle of the hull (rad) and turn rate (rad/s). */
  th: number;
  w: number;
  /** Thrust along the hull (1 = main drive, -1 = bow thrusters), across it and turning. */
  ax: number;
  ay: number;
  tq: number;
};
export const REST: State = { f: 0, l: 0, vf: 0, vl: 0, th: 0, w: 0, ax: 0, ay: 0, tq: 0 };

/** Something from outside: a hit, the recoil of the own guns, the wave of a wormhole. */
export type Impulse = {
  t: number;
  vf: number;
  vl: number;
  w: number;
  /** The helm is lost for so long (ms). */
  stun: number;
  tag?: string;
};
/** A short detour from the order: a dodge, or room for a wormhole (`tag`: it can be called off). */
export type Detour = { from: number; to: number; f: number; l: number; tag?: string };

const STEP_MS = 25;
const DT = STEP_MS / 1000;
/** A new place in the formation reaches a ship that is on a course within this time. */
const REGROUP_MS = 1200;
/** So long before the edge of the free field a ship on a course begins to brake (s). */
const EDGE_S = 0.07;
/** A speed that one volley can give a hull at most, in hits: many hits throw it, they do not fire it off. */
const MOST_HITS = 2.4;

/** The speed to be at with `way` left: thrust, coast, and brake in time to stop there. */
const approach = (way: number, top: number, brake: number, helm: number) =>
  Math.min(top, Math.sqrt(1.3 * brake * way), helm * 0.25 * way);

const wrap = (a: number) => a - Math.round(a / (2 * Math.PI)) * 2 * Math.PI;

function step(s: State, o: Order, hull: Hull, k: number, lost: boolean): State {
  if (lost) {
    return { ...s, f: s.f + s.vf * DT, l: s.l + s.vl * DT, th: s.th + s.w * DT, ax: 0, ay: 0, tq: 0 };
  }
  const power = o.power ?? 1;
  const [thrust, brake, slide] = [hull.thrust * k * power, hull.brake * k * power, hull.slide * k * power];
  const [cos, sin] = [Math.cos(s.th), Math.sin(s.th)];
  let along: number;
  let across: number;
  let nose = o.nose;
  if (o.burn !== undefined) {
    // Turn away, and open the throttle as the bow comes round: the ship leaves in an arc.
    nose = o.burn;
    const off = Math.abs(wrap(o.burn - s.th));
    along = hull.lean === 0 ? thrust * Math.cos(o.burn) : thrust * clamp(1.25 - off / 1.5, 0, 1);
    across = 0;
  } else {
    const [ef, el] = [o.f - s.f, o.l - s.l];
    const way = Math.hypot(ef, el);
    // On a course the reference carries the speed; the helm only closes the gap to it.
    const helm = o.vf === undefined ? hull.helm : Math.max(6, hull.helm);
    const v =
      o.vf === undefined
        ? approach(way, (o.top ?? hull.top) * k, Math.min(brake, slide), helm)
        : helm * 0.25 * way;
    const u = way > 0.01 ? v / way : 0;
    const af = (o.af ?? 0) + ((o.vf ?? 0) + ef * u - s.vf) * helm;
    const al = (o.al ?? 0) + ((o.vl ?? 0) + el * u - s.vl) * helm;
    along = clamp(af * cos + al * sin, -brake, thrust);
    across = clamp(al * cos - af * sin, -slide, slide);
  }
  // A fighter on a longer way turns its nose to where it goes; the others only lean into it.
  if (nose === undefined && hull.turn > 3 && Math.hypot(s.vf, s.vl) > 45 * k && Math.hypot(o.f - s.f, o.l - s.l) > 40 * k) {
    nose = Math.atan2(s.vl, s.vf);
  }
  const wish = nose ?? hull.lean * clamp(s.vl / (hull.leanAt * k), -1, 1);
  // The war sun is a fortress without a bow: it never turns.
  const bend = hull.lean === 0 ? 0 : wrap(wish - s.th);
  // A fighter in a hurry flies faster; it does not turn faster.
  const haste = hull.turn > 3 ? 1 : Math.max(1, power);
  const spin = hull.spin * haste;
  const most = hull.turn * haste;
  const rate = clamp((o.bend ?? 0) + Math.sign(bend) * approach(Math.abs(bend), most, spin, 10), -most, most);
  const torque = clamp((rate - s.w) * 10, -spin, spin);

  const vf = s.vf + (along * cos - across * sin) * DT;
  const vl = s.vl + (along * sin + across * cos) * DT;
  const w = s.w + torque * DT;
  // Shown thrust: against what the hull can do, or against the order when it asks for more.
  const full = Math.max(1, power) * k;
  return {
    f: s.f + vf * DT,
    l: s.l + vl * DT,
    vf,
    vl,
    th: s.th + w * DT,
    w,
    ax: along / ((along > 0 ? hull.thrust : hull.brake) * full),
    ay: across / (hull.slide * full),
    tq: torque / spin,
  };
}

/** The flight of one ship: orders in, positions out. Computed ahead once, as far as anybody asks. */
export class Flight {
  /** Keeps a place inside the free field (tables, header). */
  inside: (p: Pose) => Pose = (p) => p;
  private path: State[];
  private t0: number;
  private pushes: Impulse[] = [];
  private detours: Detour[] = [];
  private dead = false;

  constructor(
    readonly hull: Hull,
    /** `scaleFor` the field; the director sets it again when the window changes its size. */
    public k: number,
    private orders: Orders,
    now: number,
    start: Partial<State> = {},
  ) {
    this.t0 = now;
    this.path = [{ ...REST, ...start }];
  }

  /** The ship at `t`; asking for later times flies on under the present orders. */
  at(t: number): State {
    const x = Math.max(0, (t - this.t0) / STEP_MS);
    const i = Math.floor(x);
    while (this.path.length < i + 2) this.advance();
    const [a, b, u] = [this.path[i], this.path[i + 1], x - i];
    const mix = (p: number, q: number) => p + (q - p) * u;
    return {
      f: mix(a.f, b.f), l: mix(a.l, b.l), vf: mix(a.vf, b.vf), vl: mix(a.vl, b.vl),
      th: mix(a.th, b.th), w: mix(a.w, b.w), ax: b.ax, ay: b.ay, tq: b.tq,
    };
  }

  /** A course that leaves the free field is not followed over the edge: the ship brakes in time and flies along it. */
  private within(order: Order): Order {
    const { vf, vl } = order;
    const kept = { ...order, ...this.inside(order) };
    if (vf === undefined || vl === undefined) return kept;
    const next = { f: order.f + vf * EDGE_S, l: order.l + vl * EDGE_S };
    const free = this.inside(next);
    if (Math.abs(free.f - next.f) > 0.01) Object.assign(kept, { vf: 0, af: 0 });
    if (Math.abs(free.l - next.l) > 0.01) Object.assign(kept, { vl: 0, al: 0 });
    return kept;
  }

  private advance() {
    const t = this.t0 + (this.path.length - 1) * STEP_MS;
    let s = this.path[this.path.length - 1];
    for (const p of this.pushes) {
      if (p.t < t || p.t >= t + STEP_MS) continue;
      const most = Math.max(this.hull.push * this.k * MOST_HITS, Math.hypot(s.vf, s.vl));
      const [vf, vl] = [s.vf + p.vf, s.vl + p.vl];
      const cut = Math.min(1, most / Math.max(1, Math.hypot(vf, vl)));
      s = { ...s, vf: vf * cut, vl: vl * cut, w: clamp(s.w + p.w, -this.hull.twist * 2, this.hull.twist * 2) };
    }
    const lost = this.dead || this.pushes.some((p) => t >= p.t && t < p.t + p.stun);
    let order = this.orders(t);
    for (const d of this.detours) {
      if (t >= d.from && t < d.to) order = { ...order, f: order.f + d.f, l: order.l + d.l, power: Math.max(1, order.power ?? 1) };
    }
    const next = step(s, lost ? order : this.within(order), this.hull, this.k, lost);
    // The edge of the free field stops a drifting ship: it never slides over a table or the header.
    const kept = this.inside(next);
    if (Math.abs(kept.l - next.l) > 0.01) next.vl = 0;
    if (Math.abs(kept.f - next.f) > 0.01) next.vf = 0;
    next.l = kept.l;
    next.f = kept.f;
    // A hit turns a hull by a few degrees: a ship on station never swings further than it can lean.
    if (!this.dead && order.nose === undefined && order.burn === undefined && this.hull.push < 200) {
      const most = this.hull.lean * 1.2;
      if (Math.abs(next.th) > most && next.w * next.th > 0) next.w = 0;
    }
    this.path.push(next);
  }

  /** Forgets the way flown before `t`. */
  trim(t: number) {
    const n = Math.min(this.path.length - 1, Math.floor((t - this.t0) / STEP_MS));
    if (n < 80) return;
    this.path.splice(0, n);
    this.t0 += n * STEP_MS;
  }

  /** Everything planned from `t` on is flown again: something new happens there. */
  private replan(t: number) {
    const keep = Math.max(1, Math.floor((t - this.t0) / STEP_MS) + 1);
    if (this.path.length > keep) this.path.length = keep;
  }

  /** From `t` on other orders apply; the ship flies on with the speed it has. */
  command(t: number, orders: Orders = this.orders) {
    const s = this.at(t);
    this.path = [{ ...s, th: this.dead ? s.th : wrap(s.th) }];
    // A ship that has not set out yet still waits for its moment under the same orders.
    this.t0 = orders === this.orders ? Math.max(t, this.t0) : t;
    this.orders = orders;
    this.pushes = this.pushes.filter((p) => p.t + p.stun > t);
    this.detours = this.detours.filter((d) => d.to > t);
  }

  /** From `t` on - now or later - other orders apply; until then the present ones do. */
  plan(t: number, orders: Orders) {
    const was = this.orders;
    this.orders = (x) => (x < t ? was(x) : orders(x));
    this.replan(t);
  }

  /** Moves the frame of the ship (its place in the formation changed); it stays where it is on screen.
   * `follow`: its orders know the new place by themselves. */
  shift(t: number, f: number, l: number, follow = false) {
    this.command(t);
    this.path[0].f += f;
    this.path[0].l += l;
    if (follow) return;
    // A course it is on moves over to the new place bit by bit.
    const was = this.orders;
    this.orders = (x) => {
      const order = was(x);
      const late = 1 - smooth((x - t) / REGROUP_MS);
      return order.vf === undefined || late <= 0 ? order : { ...order, f: order.f + f * late, l: order.l + l * late };
    };
  }

  push(p: Impulse) {
    this.pushes.push(p);
    this.replan(p.t);
  }
  dodge(d: Detour) {
    this.detours.push(d);
    this.replan(d.from);
  }
  /** Calls off what was planned under this tag. */
  forget(tag: string, now: number) {
    this.detours = this.detours.filter((d) => d.tag !== tag);
    this.pushes = this.pushes.filter((p) => p.tag !== tag || p.t < now);
    this.replan(now);
  }

  /** The engines are dead: it drifts on and turns as it did, with this last blow. */
  wreck(t: number, blow: Impulse) {
    this.command(t);
    this.dead = true;
    this.pushes = [blow];
  }
}

/**
 * A course from this place and speed to a stop at `to` after `ms` (a quintic: thrust, coast,
 * counter-thrust in one line). `power` = how much thrust it may take.
 */
export function courseTo(s: Pick<State, "f" | "l" | "vf" | "vl">, to: Pose, t0: number, ms: number, power = 4): Orders {
  const T = Math.max(0.05, ms / 1000);
  const axis = (p: number, v: number) => {
    const V = v * T;
    const [c3, c4, c5] = [-10 * p - 6 * V, 15 * p + 8 * V, -6 * p - 3 * V];
    return (u: number) => [
      p + u * (V + u * u * (c3 + u * (c4 + u * c5))),
      (V + u * u * (3 * c3 + u * (4 * c4 + u * 5 * c5))) / T,
      (u * (6 * c3 + u * (12 * c4 + u * 20 * c5))) / (T * T),
    ];
  };
  const [F, L] = [axis(s.f - to.f, s.vf), axis(s.l - to.l, s.vl)];
  return (t) => {
    const u = clamp((t - t0) / (T * 1000), 0, 1);
    const [[f, vf, af], [l, vl, al]] = [F(u), L(u)];
    return { f: to.f + f, l: to.l + l, vf, vl, af, al, power };
  };
}

/** Below this share of its thrust a flame is not lit: a coasting ship is dark. */
const DARK = 0.07;
/** A flame for a thrust of 0..1: how bright and how long. */
export function flameOf(thrust: number, weak = false): { opacity: number; length: number } {
  if (thrust < DARK) return { opacity: 0, length: 0.3 };
  const u = Math.min(1, thrust) ** 0.7;
  return { opacity: (0.25 + 0.75 * u) * (weak ? 0.5 : 1), length: 0.35 + 0.95 * u };
}

/** The thrusters of a hull: main drive, bow, and the four on its sides (fore/aft, top/bottom). */
export type Jet = "drive" | "bow" | "ft" | "fb" | "at" | "ab";
export function jetsOf(s: Pick<State, "ax" | "ay" | "tq">): Record<Jet, number> {
  return {
    drive: Math.max(0, s.ax),
    bow: Math.max(0, -s.ax),
    // A flame on the top side pushes the hull down; one fore and one aft on the other side turn it.
    ft: Math.max(0, s.ay + s.tq * 0.8),
    at: Math.max(0, s.ay - s.tq * 0.8),
    fb: Math.max(0, -s.ay - s.tq * 0.8),
    ab: Math.max(0, -s.ay + s.tq * 0.8),
  };
}
