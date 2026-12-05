import {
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
 * - `form`: scattered fighters snap into a V or a line and hold it;
 * - `screen`: the wing stands in front of one of its large ships and weaves there;
 * - `sweep`: a fast pass along the front line in close formation;
 * - `feint`: a dash at the enemy and back.
 */
export type WingOrder = "form" | "screen" | "sweep" | "feint";
const ORDERS: WingOrder[] = ["screen", "sweep", "form", "feint"];
export const ORDER_MS = 3400;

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
/** The middle of the wing goes there, takes up the shape and stays for `hold` ms. */
type Station = Pose & { shape: Shape; hold: number };
type Leg = { t: number; ms: number; from: Pose; to: Pose; bow: number };

/** Average speed of a wing that changes its station (px per ms). */
const WING_SPEED = 0.62;
/** Every wingman follows the one before him this much later. */
const WINGMAN_MS = 65;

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

  const stations = (turn: number): Station[] => {
    if (turn < 0) return [{ ...HOME, shape: "vee", hold: 0 }];
    const seed = `${squad.key}#${turn}`;
    const s = sign(seed, 3);
    const place = (f: number, l: number, shape: Shape, hold: number): Station => ({
      f: clamp(f, -room.back, room.front),
      l: clamp(l, -room.up, room.down),
      shape,
      hold,
    });
    switch (wingOrder(squad, turn * ORDER_MS)) {
      case "form": {
        const l = between(seed, 4, -90, 90);
        const shape = seeded(seed, 5) < 0.5 ? "vee" : "line";
        return [place(front * 0.3, l, "loose", 260), place(front * 0.7, l, shape, 0)];
      }
      case "screen": {
        const ward = wardAt(squad, turn);
        const f = ward ? dir * (ward.post.x - squad.home.x) : front * 0.5;
        const l = ward ? ward.post.y - squad.home.y : 0;
        return [0, s, -s * 0.8, s * 0.5, -s, 0].map((k, i) =>
          place(f + (i % 2) * 8, l + k * 44, "line", 90 + seeded(seed, 10 + i) * 140),
        );
      }
      case "sweep": {
        const far = between(seed, 6, 200, 280);
        return [
          place(front, s * far, "close", 180),
          place(front, -s * far, "close", 240),
          place(front * 0.4, -s * far * 0.3, "vee", 0),
        ];
      }
      case "feint": {
        const l = between(seed, 7, -110, 110);
        return [
          place(front * 0.15, l, "close", 320),
          place(Math.min(room.front, 240), l + s * 16, "close", 130),
          place(-30, l - s * 70, "loose", 420),
          place(front * 0.3, l - s * 40, "vee", 0),
        ];
      }
    }
  };

  /** The fighter's own place at a station of its wing. */
  const spot = (at: Station, seed: string): Pose => {
    const slot =
      at.shape === "line"
        ? { f: squad.row % 2 === 0 ? 5 : -5, l: (squad.row - (squad.count - 1) / 2) * craft.size }
        : at.shape === "loose"
          ? {
              f: vee.f * 1.3 + between(craft.key + seed, 8, -18, 18),
              l: vee.l * 1.3 + between(craft.key + seed, 9, -18, 18),
            }
          : { f: vee.f * (at.shape === "close" ? 0.85 : 1), l: vee.l * (at.shape === "close" ? 0.85 : 1) };
    return { f: at.f + slot.f - vee.f, l: at.l + slot.l - vee.l };
  };

  const legsOf = (turn: number): Leg[] => {
    const before = stations(turn - 1);
    let last = before[before.length - 1];
    let from = spot(last, `${turn - 1}`);
    let t = 0;
    return stations(turn).map((next) => {
      // Timed by the middle of the wing: the fighters arrive together.
      const way = Math.hypot(next.f - last.f, next.l - last.l);
      const ms = clamp(way / WING_SPEED, 300, 900);
      const to = spot(next, `${turn}`);
      // A fall-back is a curve, not a rail.
      const back = last.f - next.f;
      const leg = { t, ms, from, to, bow: back > 40 ? sign(`${squad.key}#${turn}`, 12) * back * 0.22 : 0 };
      t += ms + next.hold;
      last = next;
      from = to;
      return leg;
    });
  };
  const known: { turn: number; legs: Leg[] }[] = [];
  const legsAt = (turn: number) => {
    const hit = known.find((k) => k.turn === turn);
    if (hit) return hit.legs;
    const legs = legsOf(turn);
    known.unshift({ turn, legs });
    known.length = Math.min(known.length, 3);
    return legs;
  };

  const [pf, pl] = [between(craft.key, 13, 0, 6.28), between(craft.key, 14, 0, 6.28)];
  return (ms, clock = ms) => {
    const time = Math.max(0, clock - lag);
    const turn = turnOf(time);
    const t = time - turn * ORDER_MS;
    const legs = legsAt(turn);
    const leg = legs.reduce((on, g) => (g.t <= t ? g : on));
    const u = dash((t - leg.t) / leg.ms);
    const w = smooth(ms / 800);
    const f = leg.from.f + (leg.to.f - leg.from.f) * u + 2 * Math.sin(time / 230 + pf);
    const l =
      leg.from.l + (leg.to.l - leg.from.l) * u + leg.bow * Math.sin(Math.PI * u) + 3 * Math.sin(time / 190 + pl);
    return { f: w * clamp(f, -own.back, own.front), l: w * clamp(l, -own.up, own.down) };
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

/** Infantry dashes from cover to cover, mechs take a few heavy steps; nobody slides or tilts. */
function groundPatrol(craft: Craft, field: Field): Patrol {
  const mech = craft.asyncId === "mf";
  const { key } = craft;
  const room = limits(craft, craft.home, field, craft.size / 2);
  const f = Math.min(mech ? 20 : 48, craft.room * 1.6, room.front);
  const l = Math.min(mech ? 6 : 16, craft.room, room.up, room.down);
  const stopMs = between(key, 1, 1700, 3400);
  const dashMs = mech ? 1100 : 620;
  const spot = (n: number) =>
    n <= 0
      ? HOME
      : { f: f * between(`${key}#${n}`, 2, -0.35, 1), l: l * between(`${key}#${n}`, 3, -1, 1) };
  return (ms) => {
    const n = Math.floor(ms / stopMs);
    const u = clamp(((ms % stopMs) - stopMs + dashMs) / dashMs, 0, 1);
    const [a, b] = [spot(n), spot(n + 1)];
    const go = mech ? (Math.floor(u * 2) + smooth((u * 2) % 1)) / 2 : smooth(u);
    const step = u > 0 && u < 1 ? Math.abs(Math.sin(u * Math.PI * (mech ? 2 : 4))) : 0;
    return {
      f: a.f + (b.f - a.f) * (u >= 1 ? 1 : go),
      l: a.l + (b.l - a.l) * (u >= 1 ? 1 : go) - step * (mech ? 2 : 4),
    };
  };
}

export function patrolOf(craft: Craft, field: Field): Patrol {
  if (isGround(craft)) return groundPatrol(craft, field);
  if (isFighter(craft)) return fighterPatrol(craft, field);
  return isCapital(craft) ? capitalPatrol(craft, field) : escortPatrol(craft, field);
}
