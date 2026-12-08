import {
  aboveTable,
  between,
  clamp,
  dirOf,
  floorAt,
  HOME,
  isCapital,
  isFighter,
  isGround,
  limits,
  seeded,
  sign,
  smooth,
  toField,
  type Craft,
  type Field,
  type Pose,
  type Vec,
} from "./flightMath";
import type { Bolt } from "./useBattleFx";

/**
 * Battle manoeuvres - pure and deterministic: which unit flies what, along which path and when.
 * Nothing here touches the DOM or a clock; `flightDirector.ts` plays the result. The frame of the
 * plans is explained in `flightMath.ts`, the flights between the volleys are in `patrols.ts`.
 *
 * The engine decides every result. A plan only dresses it up: a shot marked as a hit ends on its
 * target, a miss passes beside it, and units are never removed or added here.
 */

// --- Tracks: a planned flight with a beginning and an end -------------------------------------

/** One point of a track: time (ms), place and speed (px/s) in the unit's frame. */
export type Knot = { t: number; f: number; l: number; vf: number; vl: number };
export type Track = { knots: Knot[] };

export const trackStart = (track: Track) => track.knots[0].t;
export const trackEnd = (track: Track) => track.knots[track.knots.length - 1].t;

/** Cubic Hermite between the knots: place and speed are continuous. */
export function sampleTrack({ knots }: Track, t: number): Pose {
  let i = 0;
  while (i < knots.length - 2 && t >= knots[i + 1].t) i += 1;
  const [a, b] = [knots[i], knots[i + 1]];
  const d = Math.max(1, b.t - a.t);
  const u = clamp((t - a.t) / d, 0, 1);
  const s = d / 1000;
  const [u2, u3] = [u * u, u * u * u];
  const at = (p: number, v: number, q: number, w: number) =>
    (2 * u3 - 3 * u2 + 1) * p + (u3 - 2 * u2 + u) * s * v + (3 * u2 - 2 * u3) * q + (u3 - u2) * s * w;
  return { f: at(a.f, a.vf, b.f, b.vf), l: at(a.l, a.vl, b.l, b.vl) };
}

/** A track through these points; the speed at each one follows from its neighbours. */
function through(start: Knot, points: (Pose & { t: number })[]): Track {
  const all = [start, ...points];
  return {
    knots: all.map((p, i): Knot => {
      if (i === 0) return start;
      if (i === all.length - 1) return { ...p, vf: 0, vl: 0 };
      const [a, b] = [all[i - 1], all[i + 1]];
      const s = (b.t - a.t) / 1000;
      return { ...p, vf: (b.f - a.f) / s, vl: (b.l - a.l) / s };
    }),
  };
}

/** A short disturbance on top of any flight: recoil, evasion, the push of a hit. */
export type Pulse = {
  t: number;
  ms: number;
  f: number;
  l: number;
  /** "swing" = out and back, "kick" = at once, then slowly back. */
  shape: "swing" | "kick";
};

export function samplePulse(p: Pulse, t: number): Pose | null {
  const u = (t - p.t) / p.ms;
  if (u <= 0 || u >= 1) return null;
  const w = p.shape === "swing" ? Math.sin(Math.PI * u) ** 2 : u < 0.12 ? smooth(u / 0.12) : 1 - smooth((u - 0.12) / 0.88);
  return { f: p.f * w, l: p.l * w };
}

/** Where a unit is and will be: what the planner has to know about a flight in progress. */
export type Flying = Craft & {
  at: (t: number) => Pose;
  /** Key of the ship a fighter covers at that time. */
  guards?: (t: number) => string | null;
};

/** Place and speed at `t`, the start of a new track that continues the current flight. */
function knotAt(c: Flying, t: number): Knot {
  const [a, b] = [c.at(t), c.at(t + 30)];
  return { t, f: a.f, l: a.l, vf: (b.f - a.f) / 0.03, vl: (b.l - a.l) / 0.03 };
}

/** Back to the place in the formation within `ms`. */
export function homeTrack(c: Flying, now: number, ms: number): Track {
  const start = knotAt(c, now);
  const brake = ms < 700 ? 0.3 : 1;
  return {
    knots: [
      { ...start, vf: start.vf * brake, vl: start.vl * brake },
      { t: now + ms, f: 0, l: 0, vf: 0, vl: 0 },
    ],
  };
}

/**
 * After the victory the fleet advances in formation: fighters dash ahead, escorts follow, the heavy
 * ships come up slowly. They hold the field for a moment and fall back into line.
 */
export function victoryTrack(c: Flying, now: number, field: Field): Track {
  const [wish, outMs, backMs] = isGround(c)
    ? [60, 2800, 3600]
    : isFighter(c)
      ? [170, 1150, 1500]
      : isCapital(c)
        ? [56, 2600, 3200]
        : [100, 1300, 1700];
  // A wing advances as one: all its fighters go equally far.
  const reach = c.squad
    ? limits(c, c.squad.home, field, c.squad.reach + 6).front
    : limits(c, c.home, field, c.size / 2 + 6).front;
  const f = Math.min(wish, reach);
  const l = isFighter(c) ? 0 : sign(c.key, 10) * Math.min(12, c.room);
  const t = now + between(c.squad?.key ?? c.key, 7, 900, 1700) + (c.squad?.index ?? 0) * 60;
  const hold = isFighter(c) ? 3400 : 1600;
  return {
    knots: [
      knotAt(c, now),
      { t, f: 0, l: 0, vf: 0, vl: 0 },
      { t: t + outMs, f: f * 0.94, l, vf: 12, vl: 0 },
      { t: t + outMs + hold, f, l, vf: 0, vl: 0 },
      { t: t + outMs + hold + backMs, f: 0, l: 0, vf: 0, vl: 0 },
    ],
  };
}

/** A destroyed ship drifts out of the line as it lies: the engines are dead, nothing steers it. */
export type Drift = { t: number; from: Pose; vf: number; vl: number };

export function driftOf(c: Flying, now: number): Drift {
  const k = knotAt(c, now);
  return {
    t: now,
    from: c.at(now),
    vf: clamp(k.vf, -40, 60) - between(c.key, 11, 6, 22),
    vl: clamp(k.vl, -50, 50) + sign(c.key, 12) * between(c.key, 13, 18, 42),
  };
}

export function sampleDrift(d: Drift, t: number): Pose {
  const s = Math.max(0, (t - d.t) / 1000);
  // The way gets shorter every second.
  const way = (1 - Math.exp(-s * 0.35)) / 0.35;
  return { f: d.from.f + d.vf * way, l: d.from.l + d.vl * way };
}

// --- The volley -------------------------------------------------------------------------------

export type PlannedShot = {
  bolt: Bolt;
  shooter: string;
  target: string;
  /** Field px: the muzzle when it fires, the point it reaches. */
  from: Vec;
  to: Vec;
  /**
   * Field px: the shooter's centre when it fires. An off-hull (relay) origin is pulled back onto the
   * hull around this point (`onHull` in `BattleVolley.tsx`, T-0169). Optional for hand-made plans.
   */
  gun?: Vec;
  /** After the start of the volley. */
  delayMs: number;
};

export type VolleyPlan = {
  tracks: Map<string, Track>;
  pulses: Map<string, Pulse[]>;
  shots: PlannedShot[];
};

/**
 * A dive lasts this long up to the shot, the way back after it (shortest, longest). Slow enough to
 * read as a fighter run, not a jump (T-0154); the way back still ends within 3.6 s of the first shot.
 */
export const DIVE_MS = [1500, 1900] as const;
export const RUN_BACK_MS = [1450, 1700] as const;
/** Time per px of the way (ms): a run takes about half a second more than the old dash. */
const RUN_PACE = 2;
/** After the shot the fighter banks away in a wide arc for this long. */
const BREAK_MS = 320;
/** The wings of a side attack one after the other: time between two waves and between wingmen. */
const WAVE_MS = 260;
const WAVES_MS = 820;
const WINGMAN_MS = 55;
/** Escorts leave the line this long before their first shot and are back this long after the last. */
const PUSH_MS = 750;
const FALL_BACK_MS = 1150;
/** Ground troops take longer for both: they advance and fall back calmly (T-0154). */
const GROUND_PUSH_MS = 1250;
export const GROUND_FALL_BACK_MS = 1800;

type Order = { bolt: Bolt; shooter: Flying; target: Flying; at: number };

/** Around the centre column: its two edges and the fighter's own lane above or below it. */
function laneOf(c: Craft, field: Field, wish: number) {
  const { plate } = field;
  if (!plate) return null;
  const dir = dirOf(c.side);
  const pad = c.size / 2 + 6;
  const room = Math.min(field.bottom.left, field.bottom.right) - c.foot;
  // Under the column only where it ends above both unit tables.
  const under = wish > 0 && plate.bottom + pad + 24 <= room;
  const inner = under ? plate.bottom + pad : Math.max(22, plate.top - pad);
  const outer = under ? room : Math.min(inner, 24);
  const rows = ((c.squad?.index ?? 0) + 0.5) / (c.squad?.count ?? 1);
  const width = Math.min(Math.abs(outer - inner), (c.squad?.count ?? 1) * 30);
  const edges = [plate.left - pad - c.home.x, plate.right + pad - c.home.x].map((x) => x * dir);
  return {
    near: Math.min(...edges),
    far: Math.max(...edges),
    l: inner + (under ? 1 : -1) * rows * width - c.home.y,
  };
}

/**
 * Around the centre column in a tight stream, spread behind it, fire, break up or down and fall
 * back the same way. The nose stays on the enemy all the time: in is a dash, out is a slide.
 */
function attackRun(c: Flying, target: Flying, now: number, fireAt: number, field: Field, seed: number): Track {
  const dir = dirOf(c.side);
  const spot = toField(target, target.at(fireAt));
  const tf = dir * (spot.x - c.home.x);
  const tl = spot.y - c.home.y;
  const wing = c.squad?.key ?? c.key;
  const [index, count] = [c.squad?.index ?? 0, c.squad?.count ?? 1];
  const inside = (l: number, f: number) =>
    clamp(l, 22 - c.home.y, floorAt(c, field, c.home.x + dir * f) - c.home.y);
  const lane = laneOf(c, field, sign(wing, 100 + (seed % 997)));
  const first = lane ? lane.far : dir * (field.width / 2 - c.home.x);

  // Not into the enemy line: the guns reach the rest of the way.
  const f = Math.max(first + 20, Math.min(first + between(c.key, 22, 50, 130), tf - 120));
  const fan = (index - (count - 1) / 2) * 46;
  const fire = { f, l: inside((lane ? lane.l + (tl - lane.l) * 0.65 : tl) + fan, f) };
  // The break is a wide banking arc away from the line of fire, not a hop.
  const turn = { f: f + 30, l: inside(fire.l + sign(wing, 200 + (seed % 991)) * 120, f + 30) };

  const way = (points: Pose[]) =>
    points.slice(1).map((p, i) => Math.hypot(p.f - points[i].f, p.l - points[i].l));
  const sum = (list: number[]) => list.reduce((a, b) => a + b, 0);
  const gates = lane ? [{ f: lane.near, l: lane.l }, { f: lane.far, l: lane.l }] : [];
  const pose = c.at(Math.max(now, fireAt - 1000));
  const diveMs = clamp(sum(way([pose, ...gates, fire])) * RUN_PACE, ...DIVE_MS);
  const start = knotAt(c, Math.max(now, fireAt - diveMs));

  /** Points with times: every stretch takes its share of `ms` by its length. */
  const timed = (from: Pose, points: Pose[], t: number, ms: number) => {
    // The first and the last stretch are longer in time: the craft picks up speed and brakes there.
    const ways = way([from, ...points]).map((d, i, all) => (d + 12) * (i === 0 || i === all.length - 1 ? 1.25 : 1));
    const total = sum(ways);
    let at = t;
    return points.map((p, i) => ({ ...p, t: (at += (ms * ways[i]) / total) }));
  };
  const back = [...gates].reverse();
  const breakMs = BREAK_MS;
  const backMs = clamp(sum(way([turn, ...back, HOME])) * RUN_PACE + breakMs, ...RUN_BACK_MS);
  return through(start, [
    ...timed(start, [...gates, fire], start.t, fireAt - start.t),
    { ...turn, t: fireAt + breakMs },
    ...timed(turn, [...back, HOME], fireAt + breakMs, backMs - breakMs),
  ]);
}

/** Escorts push out of the line, fire and fall back; infantry rushes and drops to fire. */
function pushOut(c: Flying, now: number, first: number, last: number, field: Field): Track {
  const ground = isGround(c);
  const room = limits(c, c.home, field, c.size / 2 + 6).front;
  const far = ground
    ? c.asyncId === "mf" ? 14 : between(c.key, 23, 40, 70)
    : between(c.key, 23, 60, 105);
  const f = Math.min(far, room);
  const l = sign(c.key, 24) * Math.min(16, c.room);
  const lead = ground ? 250 : 60;
  return {
    knots: [
      knotAt(c, Math.max(now, first - (ground ? GROUND_PUSH_MS : PUSH_MS))),
      { t: first - lead, f, l: l * 0.4, vf: ground ? 0 : 30, vl: 0 },
      { t: last + (ground ? 400 : 300), f: ground ? f : f * 0.95, l, vf: ground ? 0 : -40, vl: 0 },
      { t: last + (ground ? GROUND_FALL_BACK_MS : FALL_BACK_MS), f: 0, l: 0, vf: 0, vl: 0 },
    ],
  };
}

/**
 * Plans one volley: who fires when from where at whom, and every flight that goes with it. `start`
 * is the moment the bolts' own delays count from (the dice roll first). `settle` = the assignment
 * of losses comes next: units that do not fire return to their places too.
 */
export function planVolley({
  units,
  bolts,
  start,
  field,
  seed,
  afb = false,
  settle = false,
  travel,
}: {
  units: Flying[];
  bolts: Bolt[];
  start: number;
  field: Field;
  seed: number;
  afb?: boolean;
  settle?: boolean;
  /** Flight time of a shot (ms). */
  travel: (shooter: Craft, bolt: Bolt) => number;
}): VolleyPlan {
  const tracks = new Map<string, Track>();
  const pulses = new Map<string, Pulse[]>();
  const orders: Order[] = [];
  const roll = (salt: number) => seeded(`volley${seed}`, salt);

  for (const side of ["left", "right"] as const) {
    const own = units.filter((u) => u.side === side);
    const enemies = units.filter((u) => u.side !== side && (!afb || isFighter(u)));
    // A roll entry of a type no unit of this side has is not a ship's roll: relic dice such as
    // The Crown of Thalnos join the owner's rolls, but no hull on the field fires them. They stay
    // on the dice table and in the roll table (labelled by the entry's own name) - no bolt, so no
    // random ship ever shoots for them.
    const mine = bolts.filter(
      (b) => b.from === side && own.some((u) => u.baseType === b.baseType),
    );
    if (own.length === 0 || enemies.length === 0 || mine.length === 0) continue;
    // Fighters go in first, wing by wing; the big guns speak last.
    const weight = (b: Bolt) => {
      const unit = own.find((u) => u.baseType === b.baseType);
      return !unit ? 1 : isFighter(unit) || unit.asyncId === "gf" ? 0 : isCapital(unit) ? 2 : 1;
    };
    const delays = mine.map((b) => b.delayMs).sort((a, b) => a - b);
    const queue = [...mine].sort((a, b) => weight(a) - weight(b) || a.shot - b.shot);
    const wings = new Set(own.flatMap((u) => (u.squad ? [u.squad.no] : [])));
    const wave = Math.min(WAVE_MS, WAVES_MS / Math.max(1, wings.size - 1));
    queue.forEach((bolt, i) => {
      const type = own.filter((u) => u.baseType === bolt.baseType);
      const shooter = type[bolt.shot % type.length];
      // A wing stays on one part of the enemy line: the nearest ships to a chosen spot.
      const spot = seeded(shooter.squad?.key ?? `${shooter.key}:${bolt.shot}`, seed % 9973);
      const ranked = [...enemies].sort((a, b) => a.home.y - b.home.y);
      const middle = Math.floor(spot * ranked.length);
      const spread = Math.floor(roll(i * 2 + (side === "left" ? 0 : 1)) * 3) - 1;
      const target = ranked[clamp(middle + spread, 0, ranked.length - 1)];
      const { squad } = shooter;
      const again = Math.floor(bolt.shot / type.length);
      const at =
        squad && !afb
          ? delays[0] + [...wings].sort((a, b) => a - b).indexOf(squad.no) * wave + (squad.index + again) * WINGMAN_MS
          : delays[i];
      orders.push({ bolt, shooter, target, at: start + at });
    });
  }

  // 1. Flights of everyone who fires (from the current flight, so nothing jumps).
  const volleys = new Map<string, Order[]>();
  for (const o of orders) {
    volleys.set(o.shooter.key, [...(volleys.get(o.shooter.key) ?? []), o]);
  }
  const firing = new Set(orders.map((o) => o.shooter.side));
  const lastShot = Math.max(start, ...orders.map((o) => o.at));
  for (const unit of units) {
    const own = volleys.get(unit.key);
    if (isFighter(unit) && !afb && firing.has(unit.side)) {
      // Fighters without a die of their own fly with their wing.
      const lead =
        own?.[0] ??
        orders.find((o) => o.shooter.squad && o.shooter.squad.key === unit.squad?.key) ??
        null;
      if (lead) {
        tracks.set(unit.key, attackRun(unit, lead.target, start, lead.at, field, seed));
        continue;
      }
    }
    if (own && !isCapital(unit)) {
      const times = own.map((o) => o.at);
      tracks.set(unit.key, pushOut(unit, start, Math.min(...times), Math.max(...times), field));
    } else if (settle) {
      tracks.set(unit.key, homeTrack(unit, lastShot + 400, 700));
    }
  }

  const pose = (u: Flying, t: number): Pose => {
    const track = tracks.get(u.key);
    const base =
      !track || t < trackStart(track) ? u.at(t) : t < trackEnd(track) ? sampleTrack(track, t) : HOME;
    const sum = (pulses.get(u.key) ?? []).reduce((all, p) => {
      const add = samplePulse(p, t);
      return add ? { f: all.f + add.f, l: all.l + add.l } : all;
    }, base);
    return aboveTable(u, field, sum);
  };
  const add = (key: string, pulse: Pulse) => pulses.set(key, [...(pulses.get(key) ?? []), pulse]);
  const busy = (key: string, t: number) =>
    (pulses.get(key) ?? []).some((p) => p.shape === "swing" && Math.abs(p.t - t) < 760);

  // 2. Capital ships stay in the line and take every recoil.
  for (const own of volleys.values()) {
    const unit = own[0].shooter;
    if (!isCapital(unit)) continue;
    for (const { at } of own) add(unit.key, { t: at, ms: 620, f: -unit.size * 0.09, l: 0, shape: "kick" });
  }

  // 3. Shots in the order they land: each one sees what the earlier ones did to its target.
  const landing = orders
    .map((o) => ({ ...o, lands: o.at + travel(o.shooter, o.bolt) }))
    .sort((a, b) => a.lands - b.lands);
  const shots = landing.map(({ bolt, shooter, target, at, lands }, i): PlannedShot => {
    const s = roll(100 + i) < 0.5 ? -1 : 1;
    const there = toField(target, pose(target, lands));
    const to = bolt.hit
      ? there
      : { x: there.x + (roll(200 + i) - 0.5) * 50, y: there.y + s * (target.size * 0.5 + 16 + roll(300 + i) * 26) };
    const ground = isGround(target);
    const back = -(ground ? 10 : clamp(1500 / target.size, 10, 26));
    if (bolt.hit) {
      add(target.key, { t: lands, ms: ground ? 1200 : 900, f: back, l: s * back * 0.5, shape: "kick" });
    } else if (!busy(target.key, lands) && target.asyncId !== "ws") {
      // A sidestep, away from the shot that passes beside it: a fighter rolls aside, not a twitch.
      const small = isFighter(target) || target.asyncId === "dd";
      const step = ground ? 4 : small ? 24 : target.size * 0.3 + 6;
      const ms = isFighter(target) ? 720 : small ? 520 : ground ? 1100 : 900;
      add(target.key, {
        t: lands - ms * 0.45,
        ms,
        f: 0,
        l: -s * Math.min(step, Math.max(small ? 18 : 10, target.room)),
        shape: "swing",
      });
    }
    // The wing that covers this ship jinks in front of it.
    for (const guard of units) {
      if (guard.side !== target.side || guard.guards?.(lands) !== target.key) continue;
      const track = tracks.get(guard.key);
      if ((track && lands > trackStart(track) - 300) || busy(guard.key, lands)) continue;
      const k = (guard.squad?.row ?? 0) % 2 === 0 ? 1 : -1;
      add(guard.key, { t: lands - 380, ms: 720, f: 10, l: k * between(guard.key, 33, 16, 28), shape: "swing" });
    }
    const gun = toField(shooter, pose(shooter, at));
    const way = Math.hypot(to.x - gun.x, to.y - gun.y) || 1;
    const muzzle = shooter.size * 0.4;
    return {
      bolt,
      shooter: shooter.key,
      target: target.key,
      from: { x: gun.x + ((to.x - gun.x) / way) * muzzle, y: gun.y + ((to.y - gun.y) / way) * muzzle },
      to,
      gun,
      delayMs: at - start,
    };
  });
  return { tracks, pulses, shots };
}
