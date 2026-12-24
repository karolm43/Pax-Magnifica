import {
  aboveTable,
  between,
  clamp,
  dash,
  dirOf,
  HOME,
  isCapital,
  isFighter,
  isGround,
  limits,
  seeded,
  sign,
  smooth,
  type Craft,
  type Field,
  type Pose,
  type Squad,
  type Ward,
} from "./flightMath";

/**
 * What the units do between the volleys. Pure functions of time: `ms` since the unit left its place
 * (it starts there, f = l = 0) and the `clock` of its side, which all wings of the side share.
 */
export type Patrol = (ms: number, clock?: number) => Pose;

// --- Fighters: every wing has an order for a few seconds, then the next one --------------------

/**
 * A wing never stops: it circles. Every order is an orbit - a centre and two radii - and the wing
 * flies round it on one phase that runs on through all its orders (T-0154, user report
 * 2026-12-06: fighters were erratic, too fast and stopped dead).
 * - `form`: a calm, small circle in a V or a line in the middle of the own half;
 * - `screen`: a tall, narrow loop in front of one of its large ships;
 * - `sweep`: a long, flat loop up and down along the front line in close formation;
 * - `feint`: a long loop out towards the enemy and back.
 */
export type WingOrder = "form" | "screen" | "sweep" | "feint";
const ORDERS: WingOrder[] = ["screen", "sweep", "form", "feint"];
export const ORDER_MS = 6600;
/** A new order does not snap: the wing banks over from the old orbit into the new one this long. */
export const BLEND_MS = 3000;

const turnOf = (clock: number) => Math.floor(Math.max(0, clock) / ORDER_MS);

/** The wings of a side walk through the same list from different places: never the same order. */
export function wingOrder({ key, no }: Squad, clock: number): WingOrder {
  const side = key.split("/")[0];
  const at = Math.floor(seeded(side, 71) * ORDERS.length) + no + turnOf(clock) * (2 + sign(side, 72));
  return ORDERS[at % ORDERS.length];
}

function wardAt(squad: Squad, turn: number): Ward | null {
  return squad.wards.length > 0 ? squad.wards[(squad.no + turn) % squad.wards.length] : null;
}

/** The ship a fighter covers at this moment. */
export function wardOf(craft: Craft, clock: number): string | null {
  if (!craft.squad || wingOrder(craft.squad, clock) !== "screen") return null;
  return wardAt(craft.squad, turnOf(clock))?.key ?? null;
}

type Shape = "vee" | "close" | "line" | "loose";
/** The middle of the wing circles round `f`/`l` with the radii `rf`/`rl`, in the shape `shape`. */
type Orbit = Pose & { rf: number; rl: number; shape: Shape };

/** Every wingman follows the one before him this much later, on the same curve. */
const WINGMAN_MS = 120;
/** One lap of a wing round its orbit (ms): the shortest and the longest. */
const LAP_MS = [5600, 6800] as const;
/** The fighter leaves its place in the formation within this time. */
const TAKE_OFF_MS = 1600;

/**
 * The flight model of a fighter on patrol: it chases its point on the orbit like a pilot, never
 * like a cursor. Speed stays between the two limits (px per ms) and changes by at most `FIGHTER_PUSH`
 * (px per ms²): momentum. The course turns by at most `FIGHTER_BANK` (rad per ms): a banking arc of
 * 24 px at the lowest speed, ~90 px at the top one. It never stops dead.
 */
export const FIGHTER_TOP = 0.23;
export const FIGHTER_MIN = 0.06;
const FIGHTER_PUSH = 0.00022;
export const FIGHTER_BANK = 0.0025;
/** How quickly the pilot closes a gap to its point (1/ms), and the step of the model (ms). */
const CHASE = 1 / 650;
const STEP_MS = 20;
const STEPS = Math.round(ORDER_MS / STEP_MS);

/** Place, course (rad) and speed (px per ms) of a pilot. */
type Flight = { f: number; l: number; course: number; speed: number };

/** Edges of the free space in the fighter's frame, as `limits` gives them. */
type Box = { front: number; back: number; up: number; down: number };
/** Within this distance of an edge the pilot banks away from it (px): more than its widest arc. */
const WALL = 130;
/** The point it chases stays this far inside the edges (px). */
const INSET = 36;

/** One step of the pilot from the point `goal` to the point `next` it chases, inside `box`. */
function steer(s: Flight, goal: Pose, next: Pose, box: Box): Flight {
  const inside = (v: number, low: number, high: number) =>
    low + INSET > high - INSET ? (high + low) / 2 : clamp(v, low + INSET, high - INSET);
  const keep = (p: Pose) => ({ f: inside(p.f, -box.back, box.front), l: inside(p.l, -box.up, box.down) });
  const [g, h] = [keep(goal), keep(next)];
  const away = (gap: number) => 2 * FIGHTER_TOP * clamp(1 - gap / WALL, 0, 1) ** 2;
  const wf = (h.f - g.f) / STEP_MS + (g.f - s.f) * CHASE + away(s.f + box.back) - away(box.front - s.f);
  const wl = (h.l - g.l) / STEP_MS + (g.l - s.l) * CHASE + away(s.l + box.up) - away(box.down - s.l);
  // Heading for an edge, the pilot throttles back: the nearer, the slower (never below the minimum).
  const [cf, cl] = [Math.cos(s.course), Math.sin(s.course)];
  const brake = (gap: number, toward: number) =>
    toward > 0.05
      ? (FIGHTER_MIN + (FIGHTER_TOP - FIGHTER_MIN) * clamp((gap - INSET) / (WALL - INSET), 0, 1)) / toward
      : Infinity;
  const cap = Math.min(
    brake(box.front - s.f, cf),
    brake(s.f + box.back, -cf),
    brake(box.down - s.l, cl),
    brake(s.l + box.up, -cl),
  );
  const wish = clamp(Math.min(Math.hypot(wf, wl), cap), FIGHTER_MIN, FIGHTER_TOP);
  let bend = Math.atan2(wl, wf) - s.course;
  bend -= Math.round(bend / (Math.PI * 2)) * Math.PI * 2;
  const course = s.course + clamp(bend, -FIGHTER_BANK * STEP_MS, FIGHTER_BANK * STEP_MS);
  const speed = s.speed + clamp(wish - s.speed, -FIGHTER_PUSH * STEP_MS, FIGHTER_PUSH * STEP_MS);
  return {
    f: s.f + Math.cos(course) * speed * STEP_MS,
    l: s.l + Math.sin(course) * speed * STEP_MS,
    course,
    speed,
  };
}

function fighterPatrol(craft: Craft, field: Field): Patrol {
  const squad = craft.squad ?? {
    key: craft.key,
    no: 0,
    home: craft.home,
    reach: craft.size / 2,
    index: 0,
    count: 1,
    row: 0,
    wards: [],
  };
  const dir = dirOf(craft.side);
  const span = Math.max(squad.reach, (squad.count * craft.size) / 2) + 8;
  const room = limits(craft, squad.home, field, span);
  const own = limits(craft, craft.home, field, craft.size / 2 + 4);
  const front = Math.min(room.front, between(squad.key, 2, 60, 110));
  const vee = { f: dir * (craft.home.x - squad.home.x), l: craft.home.y - squad.home.y };
  const lag = squad.index * WINGMAN_MS;
  // One phase for the whole battle: a new order changes the orbit, never the way round it.
  const turning = sign(squad.key, 16);
  const lap = between(squad.key, 15, ...LAP_MS);
  const phase = between(squad.key, 17, 0, Math.PI * 2);

  /** The orbit, kept inside the own half: the radius shrinks before the circle meets an edge. */
  const fit = (f: number, l: number, rf: number, rl: number, shape: Shape): Orbit => {
    const wf = Math.min(rf, (room.front + room.back) / 2);
    const wl = Math.min(rl, (room.up + room.down) / 2);
    return {
      f: clamp(f, wf - room.back, room.front - wf),
      l: clamp(l, wl - room.up, room.down - wl),
      rf: wf,
      rl: wl,
      shape,
    };
  };

  const orbitOf = (turn: number): Orbit => {
    if (turn < 0) return { ...HOME, rf: 0, rl: 0, shape: "vee" };
    const seed = `${squad.key}#${turn}`;
    switch (wingOrder(squad, turn * ORDER_MS)) {
      case "form":
        return fit(front * 0.45, between(seed, 4, -90, 90), 34, 46, seeded(seed, 5) < 0.5 ? "vee" : "line");
      case "screen": {
        const ward = wardAt(squad, turn);
        const f = ward ? dir * (ward.post.x - squad.home.x) : front * 0.5;
        const l = ward ? ward.post.y - squad.home.y : 0;
        return fit(f, l, 22, 62, "line");
      }
      case "sweep":
        return fit(front * 0.7, sign(seed, 3) * between(seed, 8, 0, 40), 46, between(seed, 6, 150, 210), "close");
      case "feint":
        return fit(Math.min(room.front, 240) - 100, between(seed, 7, -90, 90), 100, 44, "close");
    }
  };
  const known = new Map<number, Orbit>();
  const orbitAt = (turn: number) => {
    let hit = known.get(turn);
    if (!hit) {
      if (known.size > 3) known.clear();
      hit = orbitOf(turn);
      known.set(turn, hit);
    }
    return hit;
  };

  /** The fighter's own place in the shape of its wing, relative to the middle of the wing. */
  const slotOf = (shape: Shape, turn: number): Pose => {
    if (shape === "line") {
      return { f: squad.row % 2 === 0 ? 5 : -5, l: (squad.row - (squad.count - 1) / 2) * craft.size };
    }
    if (shape === "loose") {
      return {
        f: vee.f * 1.3 + between(`${craft.key}${turn}`, 8, -18, 18),
        l: vee.l * 1.3 + between(`${craft.key}${turn}`, 9, -18, 18),
      };
    }
    const k = shape === "close" ? 0.85 : 1;
    return { f: vee.f * k, l: vee.l * k };
  };

  /** The point the fighter chases: its slot on the orbit; a new order blends in over `BLEND_MS`. */
  const goal = (time: number): Pose => {
    const turn = turnOf(time);
    const [a, b] = [orbitAt(turn - 1), orbitAt(turn)];
    const w = smooth((time - turn * ORDER_MS) / BLEND_MS);
    const mix = (x: number, y: number) => x + (y - x) * w;
    const [sa, sb] = [slotOf(a.shape, turn - 1), slotOf(b.shape, turn)];
    const th = turning * (time / lap) * Math.PI * 2 + phase;
    return {
      f: mix(a.f, b.f) + mix(a.rf, b.rf) * Math.cos(th) + mix(sa.f, sb.f) - vee.f,
      l: mix(a.l, b.l) + mix(a.rl, b.rl) * Math.sin(th) + mix(sa.l, sb.l) - vee.l,
    };
  };

  // The flight is integrated once and kept: the pilot at the start of every order, and the path of
  // the last few orders in steps of `STEP_MS`. Pure in time - the same clock gives the same place.
  const starts = new Map<number, Flight>([[0, { ...HOME, course: 0, speed: FIGHTER_MIN }]]);
  const paths = new Map<number, Float64Array>();
  const fly = (from: Flight, turn: number, keep: Float64Array | null): Flight => {
    let s = from;
    for (let i = 0; i < STEPS; i += 1) {
      if (keep) [keep[i * 2], keep[i * 2 + 1]] = [s.f, s.l];
      const t = turn * ORDER_MS + i * STEP_MS;
      s = steer(s, goal(t), goal(t + STEP_MS), own);
    }
    if (keep) [keep[STEPS * 2], keep[STEPS * 2 + 1]] = [s.f, s.l];
    return s;
  };
  const startOf = (turn: number): Flight => {
    let at = turn;
    while (!starts.has(at)) at -= 1;
    let s = starts.get(at)!;
    for (; at < turn; at += 1) {
      s = fly(s, at, null);
      starts.set(at + 1, s);
    }
    return s;
  };
  const pathOf = (turn: number) => {
    let hit = paths.get(turn);
    if (!hit) {
      if (paths.size > 2) paths.clear();
      hit = new Float64Array(STEPS * 2 + 2);
      starts.set(turn + 1, fly(startOf(turn), turn, hit));
      paths.set(turn, hit);
    }
    return hit;
  };

  return (ms, clock = ms) => {
    const time = Math.max(0, clock - lag);
    const turn = turnOf(time);
    const path = pathOf(turn);
    const at = Math.min(STEPS - 1e-9, (time - turn * ORDER_MS) / STEP_MS);
    const i = Math.floor(at);
    const u = at - i;
    const f = path[i * 2] + (path[i * 2 + 2] - path[i * 2]) * u;
    const l = path[i * 2 + 1] + (path[i * 2 + 3] - path[i * 2 + 1]) * u;
    const up = smooth(ms / TAKE_OFF_MS);
    return aboveTable(craft, field, { f: up * clamp(f, -own.back, own.front), l: up * clamp(l, -own.up, own.down) });
  };
}

// --- The other ships ----------------------------------------------------------------------------

/** Capital ships hold the line with a slow drift. */
function capitalPatrol(craft: Craft, field: Field): Patrol {
  const { key } = craft;
  const room = limits(craft, craft.home, field, craft.size / 2 + 4);
  const reach = Math.min(9, craft.room);
  const f = Math.min(reach, room.front, room.back);
  const l = Math.min(reach * 1.1, room.up, room.down);
  const [tf, tl] = [14_000 * between(key, 1, 0.85, 1.3), 12_000 * between(key, 2, 0.75, 1.15)];
  const [pf, pl] = [between(key, 3, 0, 6.28), between(key, 4, 0, 6.28)];
  return (ms) => {
    const w = smooth(ms / 3200);
    return {
      f: w * f * Math.sin((ms / tf) * Math.PI * 2 + pf),
      l: w * l * Math.sin((ms / tl) * Math.PI * 2 + pl),
    };
  };
}

/** Escorts push out of the line, hold there and fall back to another place, each in its own time. */
function escortPatrol(craft: Craft, field: Field): Patrol {
  const { key } = craft;
  const quick = craft.asyncId === "dd";
  const room = limits(craft, craft.home, field, craft.size / 2 + 4);
  const reach = craft.room * (quick ? 1 : 0.85);
  const stopMs = (quick ? 2300 : 3100) * between(key, 1, 0.85, 1.25);
  const moveMs = quick ? 900 : 1400;
  const phase = between(key, 2, 0, stopMs);
  const spot = (n: number): Pose => {
    if (n <= 0) return HOME;
    const out = n % 2 === 1;
    return {
      f: out
        ? Math.min(room.front, reach * between(`${key}#${n}`, 3, 0.7, 1))
        : -Math.min(room.back, reach * between(`${key}#${n}`, 3, 0, 0.45)),
      l: clamp(reach * between(`${key}#${n}`, 4, -0.8, 0.8), -room.up, room.down),
    };
  };
  return (ms) => {
    const time = ms + phase;
    const n = Math.floor(time / stopMs);
    const [a, b] = [spot(n), spot(n + 1)];
    const u = dash(((time % stopMs) - stopMs + moveMs) / moveMs);
    const w = smooth(ms / 1200);
    return {
      f: w * (a.f + (b.f - a.f) * u),
      l: w * clamp(a.l + (b.l - a.l) * u + 2 * Math.sin(time / 620), -room.up, room.down),
    };
  };
}

/** Ground troops move from cover to cover this long (ms), and wait there `GROUND_WAIT_MS`. */
export const GROUND_MOVE_MS = { gf: 1150, mf: 1900 } as const;
const GROUND_WAIT_MS = [2600, 4600] as const;

/**
 * Infantry moves from cover to cover, mechs take a few heavy steps; nobody slides or tilts. Calm on
 * purpose (T-0154): long, smooth moves, a short way, a small step bob, and mechs heavier still.
 */
function groundPatrol(craft: Craft, field: Field): Patrol {
  const mech = craft.asyncId === "mf";
  const { key } = craft;
  const room = limits(craft, craft.home, field, craft.size / 2);
  const f = Math.min(mech ? 18 : 40, craft.room * 1.6, room.front);
  const l = Math.min(mech ? 5 : 12, craft.room, room.up, room.down);
  const stopMs = between(key, 1, ...GROUND_WAIT_MS);
  const moveMs = mech ? GROUND_MOVE_MS.mf : GROUND_MOVE_MS.gf;
  const spot = (n: number) =>
    n <= 0
      ? HOME
      : { f: f * between(`${key}#${n}`, 2, -0.35, 1), l: l * between(`${key}#${n}`, 3, -1, 1) };
  return (ms) => {
    const n = Math.floor(ms / stopMs);
    const u = clamp(((ms % stopMs) - stopMs + moveMs) / moveMs, 0, 1);
    const [a, b] = [spot(n), spot(n + 1)];
    const go = mech ? (Math.floor(u * 2) + smooth((u * 2) % 1)) / 2 : smooth(u);
    const step = u > 0 && u < 1 ? Math.abs(Math.sin(u * Math.PI * (mech ? 2 : 3))) : 0;
    return {
      f: a.f + (b.f - a.f) * (u >= 1 ? 1 : go),
      l: a.l + (b.l - a.l) * (u >= 1 ? 1 : go) - step * (mech ? 1.5 : 2.5),
    };
  };
}

export function patrolOf(craft: Craft, field: Field): Patrol {
  if (isGround(craft)) return groundPatrol(craft, field);
  if (isFighter(craft)) return fighterPatrol(craft, field);
  return isCapital(craft) ? capitalPatrol(craft, field) : escortPatrol(craft, field);
}
