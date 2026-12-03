import type { Bolt } from "./useBattleFx";

/**
 * Battle manoeuvres - pure and deterministic: which unit flies what, along which path and when.
 * Nothing here touches the DOM or a clock; `flightDirector.ts` plays the result.
 *
 * Everything is planned in the unit's own frame relative to its place in the formation (`home`):
 * `f` = forward (towards the enemy), `l` = down the screen, `h` = heading (0 = facing the enemy,
 * positive = nose down). So both sides fly the same code, mirrored by `dirOf`.
 *
 * The engine decides every result. A plan only dresses it up: a shot marked as a hit ends on its
 * target, a miss passes beside it, and units are never removed or added here.
 */

export type Side = "left" | "right";
export type Vec = { x: number; y: number };
export type Pose = { f: number; l: number; h: number; roll?: number };

/** The battlefield in px (origin = the field's corner); `top`/`bottom` bound the formations. */
export type Field = {
  width: number;
  height: number;
  top: number;
  /** Upper edge of the unit table of each side: the tables have different heights. */
  bottom: Record<Side, number>;
  /** The centre column covers the middle: ships stop at it or fly around it, never behind it. */
  plate: { left: number; right: number; top: number; bottom: number } | null;
};

export type Craft = {
  /** `${side}:${ship id}` - stable over the battle, seeds every choice. */
  key: string;
  side: Side;
  asyncId: string;
  baseType: string;
  size: number;
  home: Vec;
  /** Fighters fly as a squadron: its key and the middle of its V. */
  squad?: { key: string; home: Vec; reach: number };
  /** From the centre down to the lower end of the hit point bar / name plate (px). */
  foot: number;
  /** Free space around the place in the formation (px), see `withRoom`. */
  room: number;
};

export const dirOf = (side: Side) => (side === "left" ? 1 : -1);

/** Field position of a pose. */
export function toField(craft: Craft, pose: { f: number; l: number }): Vec {
  return { x: craft.home.x + dirOf(craft.side) * pose.f, y: craft.home.y + pose.l };
}

/** Lowest y for the centre of a unit at `x`: nothing flies over a unit table, also not the enemy's. */
export function floorAt(craft: Craft, field: Field, x: number): number {
  const { left, right } = field.bottom;
  const edge = field.plate ?? { left: field.width * 0.4, right: field.width * 0.6 };
  const u = Math.max(0, Math.min(1, (x - edge.left) / Math.max(1, edge.right - edge.left)));
  return left + (right - left) * u - craft.foot;
}

/** The pose, kept above the unit tables (its place in the formation is always allowed). */
export function aboveTable<P extends { f: number; l: number }>(craft: Craft, field: Field, pose: P): P {
  const x = craft.home.x + dirOf(craft.side) * pose.f;
  const most = Math.max(0, floorAt(craft, field, x) - craft.home.y);
  return pose.l > most ? { ...pose, l: most } : pose;
}

/** Stable pseudo-random number in [0, 1) from a text and a salt. */
export function seeded(text: string, salt: number): number {
  let h = (salt + 1) * 2654435761;
  for (let i = 0; i < text.length; i += 1) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  h = Math.imul(h ^ (h >>> 15), 2246822507);
  h ^= h >>> 13;
  return (h >>> 0) / 4294967296;
}
const between = (text: string, salt: number, min: number, max: number) =>
  min + seeded(text, salt) * (max - min);
const sign = (text: string, salt: number) => (seeded(text, salt) < 0.5 ? -1 : 1);
const clamp = (v: number, min: number, max: number) => Math.max(min, Math.min(max, v));
export const smooth = (u: number) => {
  const c = clamp(u, 0, 1);
  return c * c * (3 - 2 * c);
};

const CAPITAL = new Set(["cv", "dn", "fs", "ws"]);
const isGround = (c: Craft) => c.asyncId === "gf" || c.asyncId === "mf";

/** How much of a drift each unit can take before it would touch its neighbour. */
export function withRoom(crafts: Craft[]): Craft[] {
  return crafts.map((c) => {
    let room = 60;
    for (const o of crafts) {
      if (o === c || o.side !== c.side || o.asyncId === "ff") continue;
      const gap = Math.hypot(o.home.x - c.home.x, o.home.y - c.home.y) - (o.size + c.size) * 0.42;
      room = Math.min(room, gap / 2);
    }
    return { ...c, room: clamp(room, 4, 60) };
  });
}

/** Distances from `home` to the edges of the side's own half, in the unit's frame. */
function limits(craft: Craft, from: Vec, field: Field, margin: number) {
  const edge = field.plate ?? { left: field.width / 2, right: field.width / 2 };
  const front = craft.side === "left" ? edge.left - from.x : from.x - edge.right;
  const back = craft.side === "left" ? from.x : field.width - from.x;
  return {
    front: Math.max(0, front - margin),
    back: Math.max(0, back - margin),
    up: Math.max(0, from.y - field.top - margin),
    down: Math.max(0, field.bottom[craft.side] - from.y - Math.max(margin, craft.foot + 4)),
  };
}

// --- Patrols: between the volleys -------------------------------------------------------------

/** A patrol: the pose `ms` after the unit left its place. Starts in formation (f = l = 0). */
export type Patrol = (ms: number) => Pose;

/**
 * A squadron flies closed loops: out along the front line, around, back past the ships it covers
 * and through its own place again. Every lap has another size and another way around.
 */
function fighterPatrol(craft: Craft, field: Field): Patrol {
  const squad = craft.squad ?? { key: craft.key, home: craft.home, reach: craft.size / 2 };
  const room = limits(craft, squad.home, field, squad.reach + 8);
  const lapMs = between(squad.key, 1, 8200, 10800);
  const ahead = Math.min(room.front * 0.8, between(squad.key, 2, 60, 110));
  const slot = {
    f: dirOf(craft.side) * (craft.home.x - squad.home.x),
    l: craft.home.y - squad.home.y,
  };
  const lapOf = (lap: number) => {
    const seed = `${squad.key}#${lap}`;
    const first = sign(squad.key, 3) * (lap % 2 === 0 ? 1 : -1);
    const s = (first < 0 ? room.up : room.down) > 70 ? first : -first;
    const space = s < 0 ? room.up : room.down;
    return {
      l: (s * Math.min(space, between(seed, 4, 120, 260))) / 2,
      b: Math.min(room.back * 0.7, between(seed, 5, 60, 260)) / 2,
    };
  };
  return (ms) => {
    const lap = Math.floor(ms / lapMs);
    const p = ((ms / lapMs) % 1) * Math.PI * 2;
    const { l, b } = lapOf(lap);
    const h = Math.atan2(l * Math.sin(p), ahead * Math.cos(p) - b * Math.sin(p));
    const [cos, sin] = [Math.cos(h), Math.sin(h)];
    // The V turns with its course: wingmen stay behind their leader.
    return {
      f: ahead * Math.sin(p) - b * (1 - Math.cos(p)) + slot.f * cos - slot.l * sin - slot.f,
      l: l * (1 - Math.cos(p)) + slot.f * sin + slot.l * cos - slot.l,
      h,
    };
  };
}

/** Escorts weave on their own slow courses; capital ships hold the line and turn a few degrees. */
function shipPatrol(craft: Craft, field: Field): Patrol {
  const capital = CAPITAL.has(craft.asyncId);
  const { key } = craft;
  const room = limits(craft, craft.home, field, craft.size / 2 + 4);
  const reach = capital ? Math.min(9, craft.room) : craft.room * (craft.asyncId === "dd" ? 1 : 0.8);
  const f = Math.min(reach, room.front, room.back);
  const l = Math.min(reach * 1.1, room.up, room.down);
  const base = capital ? 19000 : craft.asyncId === "dd" ? 9500 : 13500;
  const [tf, tl] = [base * between(key, 1, 0.85, 1.3), base * between(key, 2, 0.75, 1.15)];
  const [pf, pl] = [between(key, 3, 0, 6.28), between(key, 4, 0, 6.28)];
  const at = (ms: number) => {
    // Eased in from the place in the formation.
    const w = smooth(ms / 3200);
    return {
      f: w * f * Math.sin((ms / tf) * Math.PI * 2 + pf),
      l: w * l * Math.sin((ms / tl) * Math.PI * 2 + pl),
    };
  };
  // The whole fleet is under way: the nose follows the sideways drift of a ship that also cruises.
  const cruise = capital ? 60 : craft.asyncId === "dd" ? 34 : 28;
  return (ms) => {
    const [a, b] = [at(ms), at(ms + 60)];
    const h = Math.atan2((b.l - a.l) / 0.06, cruise + Math.max(0, (b.f - a.f) / 0.06));
    const sway = capital ? 0.07 * smooth(ms / 3200) * Math.sin((ms / tf) * Math.PI * 2 + pl) : 0;
    return { ...a, h: clamp(h, -0.6, 0.6) + sway };
  };
}

/** Infantry dashes from cover to cover, mechs take a few heavy steps; nobody slides. */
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
      ? { f: 0, l: 0 }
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
      h: (b.f > a.f ? 1 : -1) * step * (mech ? 0.05 : 0.12),
    };
  };
}

export function patrolOf(craft: Craft, field: Field): Patrol {
  if (isGround(craft)) return groundPatrol(craft, field);
  return craft.asyncId === "ff" ? fighterPatrol(craft, field) : shipPatrol(craft, field);
}

// --- Tracks: a planned flight with a beginning and an end -------------------------------------

/** One point of a track: time (ms), place and speed (px/s) in the unit's frame. */
export type Knot = { t: number; f: number; l: number; vf: number; vl: number };
/** `nose`: "path" = flies where it points, "front" = keeps facing the enemy, "none" = stands. */
export type Track = { knots: Knot[]; nose: "path" | "front" | "none" };

export const trackStart = (track: Track) => track.knots[0].t;
export const trackEnd = (track: Track) => track.knots[track.knots.length - 1].t;

/** Cubic Hermite between the knots: place and speed are continuous, so is the heading. */
export function sampleTrack(track: Track, t: number): Pose {
  const { knots, nose } = track;
  let i = 0;
  while (i < knots.length - 2 && t >= knots[i + 1].t) i += 1;
  const [a, b] = [knots[i], knots[i + 1]];
  const d = Math.max(1, b.t - a.t);
  const u = clamp((t - a.t) / d, 0, 1);
  const s = d / 1000;
  const [u2, u3] = [u * u, u * u * u];
  const at = (p: number, v: number, q: number, w: number) =>
    (2 * u3 - 3 * u2 + 1) * p + (u3 - 2 * u2 + u) * s * v + (3 * u2 - 2 * u3) * q + (u3 - u2) * s * w;
  const speed = (p: number, v: number, q: number, w: number) =>
    ((6 * u2 - 6 * u) * (p - q)) / s + (3 * u2 - 4 * u + 1) * v + (3 * u2 - 2 * u) * w;
  const vf = speed(a.f, a.vf, b.f, b.vf);
  const vl = speed(a.l, a.vl, b.l, b.vl);
  const h = nose === "path" ? Math.atan2(vl, vf) : nose === "front" ? Math.atan2(vl, 110) : 0;
  return { f: at(a.f, a.vf, b.f, b.vf), l: at(a.l, a.vl, b.l, b.vl), h };
}

/** A short disturbance on top of any flight: recoil, evasion, the push of a hit. */
export type Pulse = {
  t: number;
  ms: number;
  f: number;
  l: number;
  h: number;
  /** Barrel rolls during the pulse. */
  roll?: number;
  /** "swing" = out and back, "kick" = at once, then slowly back. */
  shape: "swing" | "kick";
};

export function samplePulse(p: Pulse, t: number): Pose | null {
  const u = (t - p.t) / p.ms;
  if (u <= 0 || u >= 1) return null;
  const w = p.shape === "swing" ? Math.sin(Math.PI * u) ** 2 : u < 0.12 ? smooth(u / 0.12) : 1 - smooth((u - 0.12) / 0.88);
  return { f: p.f * w, l: p.l * w, h: p.h * w, roll: (p.roll ?? 0) * Math.PI * 2 * smooth(u) };
}

/** Where a unit is and will be: what the planner has to know about a flight in progress. */
export type Flying = Craft & { at: (t: number) => Pose };

/** Place and speed at `t`, the start of a new track that continues the current flight. */
function knotAt(c: Flying, t: number, minSpeed = 0): Knot {
  const [a, b] = [c.at(t), c.at(t + 30)];
  const vf = (b.f - a.f) / 0.03;
  const vl = (b.l - a.l) / 0.03;
  const still = Math.hypot(vf, vl) < minSpeed;
  return { t, f: a.f, l: a.l, vf: still ? minSpeed : vf, vl: still ? 0 : vl };
}

/** Back to the place in the formation within `ms`. */
export function homeTrack(c: Flying, now: number, ms: number): Track {
  const start = knotAt(c, now);
  const brake = ms < 700 ? 0.3 : 1;
  return {
    knots: [
      { ...start, vf: start.vf * brake, vl: start.vl * brake },
      { t: now + ms, f: 0, l: 0, vf: isGround(c) ? 0 : 12, vl: 0 },
    ],
    nose: isGround(c) ? "none" : c.asyncId === "ff" ? "path" : "front",
  };
}

/** Forward distance to the middle of the field and the way around the column there (s = -1: over). */
function detour(c: Craft, field: Field, wish: number, y: number) {
  const edge = field.plate ?? { top: y - 60, bottom: y + 60 };
  // Under the column only where it ends above both unit tables.
  const room = Math.min(field.bottom.left, field.bottom.right) - c.foot;
  const s = edge.bottom + 58 <= room ? wish : -1;
  const l = (s < 0 ? edge.top - 42 : edge.bottom + 42) + between(c.key, 25, -16, 16);
  return {
    f: dirOf(c.side) * (field.width / 2 - c.home.x),
    l: clamp(l, 22, field.height - 22) - c.home.y,
  };
}

/**
 * After the victory: fighters and escorts fly on around the column, over the wrecks and back; the
 * heavy ships and the troops advance for a moment and fall back into line.
 */
export function victoryTrack(c: Flying, now: number, field: Field): Track {
  // Escorts leave one after the other: a line of ships, not one on top of the other.
  const light = !isGround(c) && c.asyncId !== "ff" && !CAPITAL.has(c.asyncId);
  const t = now + between(c.key, 7, 1300, light ? 3800 : 2000);
  const start = knotAt(c, now, c.asyncId === "ff" ? 30 : 0);
  const s = sign(c.squad?.key ?? c.asyncId, 8);
  if (!isGround(c) && !CAPITAL.has(c.asyncId)) {
    const pace = c.asyncId === "ff" ? 1 : 1.7;
    const [there, back] = [detour(c, field, s, c.home.y), detour(c, field, -s, c.home.y)];
    const far = there.f * 1.75;
    const other = field.bottom[c.side === "left" ? "right" : "left"];
    const mid = (field.top + other) / 2 - c.home.y + between(c.key, 9, -40, 40);
    const v = (there.f * 0.6) / pace;
    return {
      nose: "path",
      knots: [
        start,
        { t, f: 12, l: 0, vf: 60 / pace, vl: 0 },
        { t: t + 1900 * pace, ...there, vf: v, vl: 0 },
        { t: t + 3300 * pace, f: far, l: mid, vf: 0, vl: -s * v },
        { t: t + 4700 * pace, ...back, vf: -v, vl: 0 },
        { t: t + 6600 * pace, f: 0, l: 0, vf: 30, vl: 0 },
      ],
    };
  }  const reach = Math.min(isGround(c) ? 60 : 70, limits(c, c.home, field, c.size / 2 + 6).front);
  const side = sign(c.key, 10) * Math.min(12, c.room);
  return {
    nose: isGround(c) ? "none" : "front",
    knots: [
      start,
      { t, f: 0, l: 0, vf: 10, vl: 0 },
      { t: t + 2800, f: reach, l: side, vf: 12, vl: 0 },
      { t: t + 4200, f: reach, l: side, vf: -8, vl: 0 },
      { t: t + 8600, f: 0, l: 0, vf: 0, vl: 0 },
    ],
  };
}

/** A destroyed ship keeps its course for a while, out of the line, and starts to tumble. */
export type Drift = { t: number; from: Pose; vf: number; vl: number; spin: number };

export function driftOf(c: Flying, now: number): Drift {
  const k = knotAt(c, now);
  const pace = clamp(Math.hypot(k.vf, k.vl), 26, 90);
  const { h } = c.at(now);
  const out = h + sign(c.key, 11) * between(c.key, 12, 0.35, 0.9);
  return {
    t: now,
    from: c.at(now),
    vf: Math.cos(out) * pace,
    vl: Math.sin(out) * pace,
    spin: sign(c.key, 13) * between(c.key, 14, 0.15, 0.45),
  };
}

export function sampleDrift(d: Drift, t: number): Pose {
  const s = Math.max(0, (t - d.t) / 1000);
  // The engines are dead: the way gets shorter every second.
  const way = (1 - Math.exp(-s * 0.35)) / 0.35;
  return { f: d.from.f + d.vf * way, l: d.from.l + d.vl * way, h: d.from.h + d.spin * s * s * 0.5 };
}

// --- The volley -------------------------------------------------------------------------------

export type PlannedShot = {
  bolt: Bolt;
  shooter: string;
  target: string;
  /** Field px: the muzzle when it fires, the point it reaches. */
  from: Vec;
  to: Vec;
  /** After the start of the volley. */
  delayMs: number;
};

export type VolleyPlan = {
  tracks: Map<string, Track>;
  pulses: Map<string, Pulse[]>;
  shots: PlannedShot[];
};

/** A fighter is back in its place this long after it fired. */
export const RUN_BACK_MS = 1950;
/** A dive starts this long before its shot (the squadron patrols until then). */
const DIVE_MS = 1900;
/** Escorts leave the line this long before their first shot. */
const PUSH_MS = 1150;

type Order = { bolt: Bolt; shooter: Flying; target: Flying; at: number };

/**
 * Out of the patrol, around the centre column, dive at the target, fire, break away past it and
 * come home around the other side: one closed loop. A squadron goes the same way around.
 */
function attackRun(
  c: Flying,
  target: Flying,
  now: number,
  fireAt: number,
  field: Field,
  seed: number,
): Track {
  const dir = dirOf(c.side);
  const spot = toField(target, target.at(fireAt));
  const tf = dir * (spot.x - c.home.x);
  const tl = spot.y - c.home.y;
  const squad = c.squad?.key ?? c.key;
  const inside = (l: number) => clamp(l, 22 - c.home.y, floorAt(c, field, spot.x) - c.home.y);
  // Out over the column and back under it, or the other way around.
  const out = sign(squad, 100 + (seed % 997));
  const middle = dir * (field.width / 2 - c.home.x);
  const around = (s: number) => detour(c, field, s, spot.y).l;  const range = 190 + target.size * 0.6;
  const fire = { f: Math.max(60, tf - range), l: inside(tl + out * 70 + between(c.key, 22, -34, 34)) };
  const start = knotAt(c, Math.max(now, fireAt - DIVE_MS), 60);
  const first = Math.hypot(middle - start.f, around(out) - start.l);
  const second = Math.hypot(fire.f - middle, fire.l - around(out));
  const time = fireAt - start.t;
  const pace = clamp(((first + second) / Math.max(400, time)) * 1000, 160, 900);
  const course = Math.atan2(tl - fire.l, tf - fire.f);
  const passes = middle > start.f + 40 && middle < fire.f - 20;
  return {
    nose: "path",
    knots: [
      start,
      ...(passes
        ? [{ t: start.t + time * clamp(first / (first + second), 0.3, 0.75), f: middle, l: around(out), vf: pace, vl: 0 }]
        : []),
      { t: fireAt, ...fire, vf: Math.cos(course) * pace * 0.85, vl: Math.sin(course) * pace * 0.85 },
      {
        t: fireAt + 420,
        f: Math.max(fire.f + 10, tf - range * 0.4),
        l: inside(tl - out * 105),
        vf: -pace * 0.1,
        vl: -out * pace * 0.5,
      },
      { t: fireAt + 1100, f: Math.min(middle, fire.f), l: around(-out), vf: -pace, vl: 0 },
      { t: fireAt + RUN_BACK_MS, f: 0, l: 0, vf: 40, vl: 0 },
    ],
  };
}
/** Escorts push out of the line, fire and fall back; infantry rushes and drops to fire. */
function pushOut(c: Flying, now: number, first: number, last: number, field: Field): Track {
  const ground = isGround(c);
  const room = limits(c, c.home, field, c.size / 2 + 6).front;
  const far = ground
    ? c.asyncId === "mf" ? 16 : between(c.key, 23, 46, 84)
    : between(c.key, 23, 60, 105);
  const f = Math.min(far, room);
  const l = sign(c.key, 24) * Math.min(16, c.room);
  const lead = ground ? 200 : 60;
  return {
    nose: ground ? "none" : "front",
    knots: [
      knotAt(c, Math.max(now, first - PUSH_MS)),
      { t: first - lead, f, l: l * 0.4, vf: ground ? 0 : 36, vl: 0 },
      { t: last + 420, f: ground ? f : f * 0.92, l, vf: ground ? 0 : -26, vl: 0 },
      { t: last + 1500, f: 0, l: 0, vf: 0, vl: 0 },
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
    const enemies = units.filter((u) => u.side !== side && (!afb || u.asyncId === "ff"));
    const mine = bolts.filter((b) => b.from === side);
    if (own.length === 0 || enemies.length === 0 || mine.length === 0) continue;
    // Fighters go in first, squadron by squadron; the big guns speak last.
    const weight = (b: Bolt) => {
      const id = own.find((u) => u.baseType === b.baseType)?.asyncId;
      return id === "ff" || id === "gf" ? 0 : id && CAPITAL.has(id) ? 2 : 1;
    };
    const delays = mine.map((b) => b.delayMs).sort((a, b) => a - b);
    const queue = [...mine].sort((a, b) => weight(a) - weight(b) || a.shot - b.shot);
    queue.forEach((bolt, i) => {
      const type = own.filter((u) => u.baseType === bolt.baseType);
      const pool = type.length > 0 ? type : own;
      const shooter = pool[bolt.shot % pool.length];
      // A squadron stays on one part of the enemy line: the nearest ships to a chosen spot.
      const spot = seeded(shooter.squad?.key ?? `${shooter.key}:${bolt.shot}`, seed % 9973);
      const ranked = [...enemies].sort((a, b) => a.home.y - b.home.y);
      const middle = Math.floor(spot * ranked.length);
      const spread = Math.floor(roll(i * 2 + (side === "left" ? 0 : 1)) * 3) - 1;
      const target = ranked[clamp(middle + spread, 0, ranked.length - 1)];
      orders.push({ bolt, shooter, target, at: start + delays[i] });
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
    if (unit.asyncId === "ff" && !afb && firing.has(unit.side)) {
      // Fighters without a die of their own fly with their squadron.
      const lead =
        own?.[0] ??
        orders.find((o) => o.shooter.squad && o.shooter.squad.key === unit.squad?.key) ??
        null;
      if (lead) {
        tracks.set(unit.key, attackRun(unit, lead.target, start, lead.at, field, seed));
        continue;
      }
    }
    if (own && !CAPITAL.has(unit.asyncId)) {
      const times = own.map((o) => o.at);
      tracks.set(unit.key, pushOut(unit, start, Math.min(...times), Math.max(...times), field));
    } else if (settle) {
      tracks.set(unit.key, homeTrack(unit, lastShot + 700, 800));
    }
  }

  const pose = (u: Flying, t: number): Pose => {
    const track = tracks.get(u.key);
    const base =
      !track || t < trackStart(track)
        ? u.at(t)
        : t < trackEnd(track)
          ? sampleTrack(track, t)
          : { f: 0, l: 0, h: 0 };
    const sum = (pulses.get(u.key) ?? []).reduce((all, p) => {
      const add = samplePulse(p, t);
      return add ? { f: all.f + add.f, l: all.l + add.l, h: all.h + add.h } : all;
    }, base);
    return aboveTable(u, field, sum);
  };
  const add = (key: string, pulse: Pulse) => pulses.set(key, [...(pulses.get(key) ?? []), pulse]);

  // 2. Capital ships turn their side to the enemy for the first shot and take every recoil.
  for (const [key, own] of volleys) {
    const unit = own[0].shooter;
    if (!CAPITAL.has(unit.asyncId)) continue;
    const times = own.map((o) => o.at).sort((a, b) => a - b);
    add(key, {
      t: times[0] - 700,
      ms: times[times.length - 1] - times[0] + 1900,
      f: 0,
      l: 0,
      h: sign(key, 31 + (seed % 7)) * between(key, 32, 0.16, 0.3) * (unit.asyncId === "ws" ? 0.3 : 1),
      shape: "swing",
    });
    for (const t of times) add(key, { t, ms: 620, f: -unit.size * 0.09, l: 0, h: 0, shape: "kick" });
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
    const small = target.asyncId === "ff" || target.asyncId === "dd";
    const back = -(isGround(target) ? 14 : clamp(1500 / target.size, 10, 26));
    const busy = (pulses.get(target.key) ?? []).some((p) => p.shape === "swing" && Math.abs(p.t - lands) < 600);
    if (bolt.hit) {
      add(target.key, {
        t: lands,
        ms: 1150,
        f: back,
        l: s * back * 0.5,
        h: isGround(target) ? -0.16 : s * (small ? 0.5 : CAPITAL.has(target.asyncId) ? 0.1 : 0.24),
        shape: "kick",
      });
    } else if (!busy && target.asyncId !== "ws") {
      // Away from the shot that passes beside it.
      add(target.key, {
        t: lands - 420,
        ms: 1000,
        f: 0,
        l: -s * Math.min(isGround(target) ? 5 : target.size * 0.3 + 6, Math.max(10, target.room)),
        h: isGround(target) ? 0.1 : -s * (CAPITAL.has(target.asyncId) ? 0.06 : 0.26),
        roll: small && !isGround(target) ? 1 : 0,
        shape: "swing",
      });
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
      delayMs: at - start,
    };
  });
  return { tracks, pulses, shots };
}
