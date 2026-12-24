import { courseTo, scaleFor, type Flight, type Orders } from "./flightBody";
import {
  between,
  clamp,
  dirOf,
  floorAt,
  isCapital,
  isFighter,
  isGround,
  limits,
  seeded,
  sign,
  toField,
  type Craft,
  type Field,
  type Pose,
  type Vec,
} from "./flightMath";
import { curve, fly, lengthOf, type Leg, type Spot, type Track } from "./fighterPath";
import type { March } from "./groundMoves";
import type { Bolt } from "./useBattleFx";

/**
 * Battle manoeuvres - deterministic, no DOM, no clock of their own: who fires at whom, which way a
 * fighter attacks, what a shot does to the ship that fires it and to the one it hits. A plan gives orders
 * and blows to the bodies (`flightBody.ts`); `flightDirector.ts` draws where they are.
 *
 * The engine decides every result. A plan only dresses it up: a shot marked as a hit ends on its
 * target at its time, a miss passes beside it, and units are never removed or added here.
 */

/** A unit of the plan: a ship with a body, or a ground unit on the march. */
export type Flying = Craft & {
  at: (t: number) => Pose;
  /** A war sun on its way: it is in the battle from then on. */
  due?: number;
  flight?: Flight;
  march?: March;
};

// --- A sortie of one fighter: out, a shot in passing, a wide turn, home from behind -----------------

/** Speed on the straights and radius of the turns (px/s, px on the reference field), turn rate (rad/s). */
const ATTACK = { top: 640, r: 165, turn: 2.3, thrust: 950 };
/** A fighter in an attack uses all it has (`Order.power`). */
const ATTACK_POWER = 2.4;
/** It goes at most this much faster than it likes, to be in time for its shot. */
const HASTE = 1.6;

type Run = {
  /** Where it fires, nose on its target, and when; it holds the line for `lead` px for further shots. */
  aim: Spot;
  at: number;
  lead: number;
  /** It breaks away to this side if there is room. */
  side: 1 | -1;
  top: number;
  r: number;
};

/** How far a course leaves the free field: headers above, unit tables below (px). */
function strays(track: Track, c: Craft, field: Field): number {
  let most = 0;
  for (let i = 0; i < track.points.length; i += 4) {
    const { x, y } = toField(c, track.points[i]);
    most = Math.max(most, field.top + c.size * 0.4 - y, y - Math.max(c.home.y, floorAt(c, field, x)));
  }
  return most;
}

/** Peels off to one side and comes back onto the line to its target; straight when the way is short. */
function outbound(start: Spot, aim: Spot, r: number, seed: string): Leg[] {
  const direct = curve(start, aim, r);
  const [df, dl] = [aim.f - start.f, aim.l - start.l];
  const way = Math.hypot(df, dl);
  if (way < 3.2 * r) return direct;
  const off = sign(seed, 51) * between(seed, 52, 0.25, 0.8) * r;
  const u = between(seed, 53, 0.34, 0.46);
  const mid = { f: start.f + df * u - (dl / way) * off, l: start.l + dl * u + (df / way) * off };
  const bent = { ...mid, psi: Math.atan2(aim.l - mid.l, aim.f - mid.f) };
  const legs = [...curve(start, bent, r), ...curve(bent, aim, r)];
  return lengthOf(legs) < 1.3 * way ? legs : direct;
}

/** Plans the whole course of one fighter once. The end of it, or null when there is no time for it. */
function sortie(c: Flying, now: number, field: Field, run: Run, seed: string): number | null {
  const flight = c.flight!;
  const k = scaleFor(field.width);
  const back = limits(c, c.home, field, c.size / 2 + 4).back;
  const gate = { f: -Math.min(46 * k, back), l: 0, psi: 0 };
  const end = { f: run.aim.f + run.lead * Math.cos(run.aim.psi), l: run.aim.l + run.lead * Math.sin(run.aim.psi), psi: run.aim.psi };
  const planAt = (t: number) => {
    const s = flight.at(t);
    const start = { f: s.f, l: s.l, psi: s.th };
    const v0 = Math.max(0, s.vf * Math.cos(s.th) + s.vl * Math.sin(s.th));
    let best: { track: Track; aimMs: number; off: number } | null = null;
    for (const [side, q] of [[run.side, 1], [-run.side, 1], [run.side, 0.75], [-run.side, 0.75], [run.side, 0.55]]) {
      if (best && best.off < 4) break;
      const r = run.r * q * k;
      const out = outbound(start, run.aim, r, seed);
      const legs = [...out, { len: run.lead, bend: 0 }, ...curve(end, gate, r, side as 1 | -1), { len: -gate.f, bend: 0 }];
      const track = fly(start, legs, { v0, top: run.top * k, turn: ATTACK.turn, thrust: ATTACK.thrust * k });
      const off = strays(track, c, field);
      if (!best || off < best.off) best = { track, aimMs: track.when(lengthOf(out)), off };
    }
    return best!;
  };
  let t0 = Math.max(now, run.at - 2000);
  t0 = Math.max(now, run.at - planAt(t0).aimMs);
  const { track, aimMs } = planAt(t0);
  const rate = aimMs / Math.max(1, run.at - t0);
  if (rate > HASTE) return null;
  flight.plan(t0, (t) => {
    if (t >= run.at) return { ...track.at(aimMs + t - run.at), power: ATTACK_POWER };
    const o = track.at((t - t0) * rate);
    const more = (v: number | undefined, by: number) => (v === undefined ? undefined : v * by);
    return {
      ...o,
      vf: more(o.vf, rate), vl: more(o.vl, rate), bend: more(o.bend, rate),
      af: more(o.af, rate * rate), al: more(o.al, rate * rate),
      power: ATTACK_POWER,
    };
  });
  return run.at + track.ms - aimMs;
}

/** A fighter far from its place flies home in a curve and comes in from behind. Its time (ms), 0 = it is near. */
export function homeward(c: Flying, now: number, field: Field): number {
  const flight = c.flight!;
  const k = scaleFor(field.width);
  const s = flight.at(now);
  if (Math.hypot(s.f, s.l) < 60 * k) return 0;
  const gate = { f: -Math.min(40 * k, limits(c, c.home, field, c.size / 2 + 4).back), l: 0, psi: 0 };
  const start = { f: s.f, l: s.l, psi: s.th };
  const r = 80 * k;
  const course = (side?: 1 | -1) =>
    fly(start, [...curve(start, gate, r, side), { len: -gate.f, bend: 0 }], {
      v0: Math.max(0, s.vf * Math.cos(s.th) + s.vl * Math.sin(s.th)), top: 430 * k, turn: 2.8, thrust: ATTACK.thrust * k,
    });
  let track = course();
  if (strays(track, c, field) > 4) {
    track = [course(1), course(-1)].sort((a, b) => strays(a, c, field) - strays(b, c, field))[0];
  }
  flight.command(now, (t) => ({ ...track.at(t - now), power: ATTACK_POWER }));
  return track.ms;
}

const fightersOf = (units: Flying[]) =>
  units
    .filter((u) => u.squad && u.flight)
    .sort((a, b) => a.squad!.no - b.squad!.no || a.squad!.index - b.squad!.index);

/** The last moment of a flight that somebody has to wait for, by unit key. */
export type Busy = Map<string, number>;

/**
 * After the victory the fleet advances in formation: the fighters fly loops of honour in front of the line, the
 * escorts follow, the heavy ships come up slowly. They hold the field for a moment and fall back.
 */
export function flyVictory(units: Flying[], now: number, field: Field): Busy {
  const busy: Busy = new Map();
  const k = scaleFor(field.width);
  fightersOf(units).forEach((c, i) => {
    const r = 105;
    const front = limits(c, c.home, field, c.size / 2 + 6).front;
    const f = Math.max(40 * k, Math.min(between(c.key, 7, 130, 230) * k, front - r * k));
    const at = now + 1500 + i * 230 + between(c.key, 8, 0, 400);
    const aim = { f, l: between(c.key, 9, -40, 40) * k, psi: 0 };
    const end = sortie(c, now, field, { aim, at, lead: 0, side: i % 2 ? 1 : -1, top: 330, r }, `${c.key}!`);
    if (end !== null) busy.set(c.key, end);
  });
  for (const c of units) {
    if (c.march) c.march.victory(now);
    if (isFighter(c) || !c.flight) continue;
    const heavy = isCapital(c);
    const f = Math.min((heavy ? 56 : 100) * k, limits(c, c.home, field, c.size / 2 + 6).front);
    const l = sign(c.key, 10) * Math.min(12, c.room);
    const out = now + between(c.key, 7, 900, 1700);
    const back = out + (heavy ? 5200 : 3600);
    c.flight.plan(out, (t) => (t < back ? { f, l, power: 0.8, top: heavy ? 22 : 60 } : { f: 0, l: 0, power: 0.7, top: heavy ? 18 : 50 }));
    busy.set(c.key, back + (heavy ? 5000 : 3000));
  }
  return busy;
}

/** Straight home for a choice of the viewer: quick, but as fast as it can stop again. */
export function recall(c: Flying, now: number, field: Field): number {
  const curved = isFighter(c) && c.flight ? homeward(c, now, field) : 0;
  if (curved > 0) return now + curved;
  const pose = c.at(now);
  const ms = clamp((Math.hypot(pose.f, pose.l) / scaleFor(field.width)) * 6, 420, 1100);
  c.flight?.command(now, courseTo(c.flight.at(now), { f: 0, l: 0 }, now, ms, 8));
  c.march?.goHome(now, 420);
  return now + ms;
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

/** The fighters of a side fire pair by pair, spread over the salvo but within this time; the second of a pair
 *  a moment later. */
const PAIRS_MS = [420, 900] as const;
const PAIR_MS = 280;
const WINGMAN_MS = 110;
/** Their lines lie this far apart at most: up and down from the place of a fighter (px, reference field). */
const LANES = 320;
const AGAIN_MS = 130;
/** The escorts are back this long after the first shot: the losses are assigned next (`HOLD_TAIL_MS`). */
const HOME_BY_MS = 3450;
/** Escorts leave the line this long before their first shot and fall back this long after the last. */
const PUSH_MS = 1500;
const STAY_MS = 260;

type Fire = { bolt: Bolt; shooter: Flying; target: Flying; at: number };

/** How hard a round strikes, by the ship that fires it. */
const punchOf = (c: Craft) => (isFighter(c) ? 0.75 : isCapital(c) ? 1.25 : 1);

/**
 * Behind the centre column and out on the enemy side, on a line of its own: the fighter fires in the open,
 * nose on its target, never from behind the column, and turns there. Nobody stops or turns behind it.
 */
function aimOf(c: Flying, target: Flying, at: number, field: Field, seed: string, lane: number): Spot {
  const k = scaleFor(field.width);
  const dir = dirOf(c.side);
  const plate = field.plate ?? { left: field.width / 2, right: field.width / 2 };
  const far = (c.side === "left" ? plate.right - c.home.x : c.home.x - plate.left) + c.size * 0.6 + 12 * k;
  const there = toField(target, target.at(at));
  const [tf, tl] = [dir * (there.x - c.home.x), there.y - c.home.y];
  const deep = far + between(seed, 31, 0, 260) * k;
  const f = Math.max(far, Math.min(deep, tf - 90 * k));
  const floor = Math.min(floorAt(c, field, c.home.x), floorAt(c, field, c.home.x + dir * f));
  const up = Math.max(-LANES * k, field.top - c.home.y + c.size);
  const down = clamp(floor - c.home.y, 0, LANES * k);
  const l = up + (down - up) * lane;
  const psi = tf > f + 40 * k ? clamp(Math.atan2(tl - l, tf - f), -0.6, 0.6) : 0;
  // The last turn onto the target is flown in the open as well.
  return { f: f + ATTACK.r * k * Math.abs(Math.sin(psi)) * 0.6, l, psi };
}

/**
 * Plans one volley: who fires when from where at whom, and every flight and blow that goes with it.
 * `start` is the moment the bolts' own delays count from (the dice roll first).
 */
export function planVolley({
  units,
  bolts,
  start,
  field,
  seed,
  afb = false,
  travel,
}: {
  units: Flying[];
  bolts: Bolt[];
  start: number;
  field: Field;
  seed: number;
  afb?: boolean;
  /** Flight time of a shot (ms). */
  travel: (shooter: Craft, bolt: Bolt) => number;
}): { shots: PlannedShot[]; busy: Busy } {
  const busy: Busy = new Map();
  const fires: Fire[] = [];
  /** When a fighter passes its target. */
  const passes = new Map<string, number>();
  const k = scaleFor(field.width);
  const roll = (salt: number) => seeded(`volley${seed}`, salt);

  for (const side of ["left", "right"] as const) {
    const own = units.filter((u) => u.side === side);
    const others = units.filter((u) => u.side !== side && (!afb || isFighter(u)));
    // A roll entry of a type no unit of this side has is not a ship's roll: relic dice such as
    // The Crown of Thalnos join the owner's rolls, but no hull on the field fires them. They stay
    // on the dice table and in the roll table (labelled by the entry's own name) - no bolt, so no
    // random ship ever shoots for them.
    const mine = bolts.filter(
      (b) => b.from === side && own.some((u) => u.baseType === b.baseType),
    );
    if (own.length === 0 || others.length === 0 || mine.length === 0) continue;
    // Nobody shoots at a war sun that is still on its way (a volley with no other target waits for it).
    const opens = start + Math.min(...mine.map((b) => b.delayMs));
    const there = others.filter((u) => (u.due ?? 0) <= opens);
    const enemies = there.length > 0 ? there : others;
    // Fighters go in first, wing by wing; the big guns speak last.
    const weight = (b: Bolt) => {
      const unit = own.find((u) => u.baseType === b.baseType);
      return !unit ? 1 : isFighter(unit) || unit.asyncId === "gf" ? 0 : isCapital(unit) ? 2 : 1;
    };
    const delays = mine.map((b) => b.delayMs).sort((a, b) => a - b);
    const queue = [...mine].sort((a, b) => weight(a) - weight(b) || a.shot - b.shot);
    const flock = fightersOf(own).map((u) => u.key);
    const span = clamp(delays[delays.length - 1] - delays[0], ...PAIRS_MS);
    const gap = Math.min(PAIR_MS, span / Math.max(1, Math.ceil(flock.length / 2) - 1));
    const passOf = (key: string) => {
      const i = flock.indexOf(key);
      return delays[0] + Math.floor(i / 2) * gap + (i % 2) * WINGMAN_MS + between(key, 41, 0, 40);
    };
    if (!afb && mine.some((b) => own.some((u) => u.baseType === b.baseType && isFighter(u)))) {
      for (const key of flock) passes.set(key, start + passOf(key));
    }
    queue.forEach((bolt, i) => {
      const type = own.filter((u) => u.baseType === bolt.baseType);
      const shooter = type[bolt.shot % type.length];
      const spot = seeded(`${shooter.key}:${bolt.shot}`, seed % 9973);
      const ranked = [...enemies].sort((a, b) => a.home.y - b.home.y);
      const middle = Math.floor(spot * ranked.length);
      const spread = Math.floor(roll(i * 2 + (side === "left" ? 0 : 1)) * 3) - 1;
      const target = ranked[clamp(middle + spread, 0, ranked.length - 1)];
      const { squad } = shooter;
      const again = Math.floor(bolt.shot / type.length);
      const at =
        squad && !afb
          ? passOf(shooter.key) + again * AGAIN_MS
          : delays[i];
      fires.push({ bolt, shooter, target, at: start + at });
    });
  }
  if (fires.length === 0) return { shots: [], busy };

  // 1. The fighters attack, each on its own line, also those without a die of their own. Wingmen break
  // away to different sides, unless the target already pulls one of them round.
  const homeBy = Math.min(...fires.map((o) => o.at)) + HOME_BY_MS;
  const flown = { left: 0, right: 0 };
  fightersOf(units).forEach((c) => {
    const i = flown[c.side]++;
    const at = passes.get(c.key);
    if (at === undefined) return;
    const own = fires.filter((o) => o.shooter.key === c.key);
    const enemies = units.filter((u) => u.side !== c.side && (u.due ?? 0) <= at);
    const target = own[0]?.target ?? enemies[Math.floor(seeded(c.key, seed % 9973) * enemies.length)];
    if (!target) return;
    const key = `${c.key}@${seed}`;
    // The golden ratio spreads the lanes: neighbours in the wing fly far from each other.
    const aim = aimOf(c, target, at, field, key, (0.5 + i * 0.618) % 1);
    const side = Math.abs(aim.psi) > 0.25 ? (Math.sign(aim.psi) as 1 | -1) : i % 2 ? 1 : -1;
    // It flies on past its shot, one further than the other, before it turns away.
    const shots = own.length > 1 ? ((own[own.length - 1].at - at) / 1000) * ATTACK.r * ATTACK.turn * k : 0;
    const lead = shots + between(key, 35, 0, 190) * k;
    const top = ATTACK.top * between(key, 33, 0.84, 1.06);
    const end = sortie(c, start, field, { aim, at, lead, side, top, r: ATTACK.r * between(key, 34, 0.9, 1.1) }, key);
    if (end !== null) busy.set(c.key, end);
  });

  // 2. Escorts come out of the line to fire and fall back; capital ships stand and take the recoil.
  const salvos = new Map<string, Fire[]>();
  for (const o of fires) salvos.set(o.shooter.key, [...(salvos.get(o.shooter.key) ?? []), o]);
  for (const own of salvos.values()) {
    const unit = own[0].shooter;
    const [first, last] = [Math.min(...own.map((o) => o.at)), Math.max(...own.map((o) => o.at))];
    if (unit.march) unit.march.assault(start, first, last);
    if (!unit.flight || isFighter(unit)) continue;
    if (isCapital(unit) || unit.flight.hull.push < 20) {
      const { push, stun } = unit.flight.hull;
      for (const { at } of own) unit.flight.push({ t: at, vf: -0.42 * push * k, vl: 0, w: 0, stun: stun * 0.4 });
      continue;
    }
    const room = limits(unit, unit.home, field, unit.size / 2 + 6).front;
    const f = Math.min(between(unit.key, 23, 60, 105) * k, room);
    const l = sign(unit.key, 24) * Math.min(18 * k, unit.room);
    const until = last + STAY_MS;
    const out: Orders = (t) => (t < until ? { f, l, power: 1.5, top: 130 } : { f: 0, l: 0, power: 1.1, top: 110 });
    unit.flight.plan(Math.max(start, first - PUSH_MS), out);
    busy.set(unit.key, homeBy);
  }

  // 3. Shots in the order they land: each one sees what the earlier ones did to its target.
  // Nothing is hit behind the centre column: such a shot goes to the enemy nearest to it in height that is in
  // the open then. Its time and its roll stay.
  const hidden = (u: Flying, { x, y }: Vec) => {
    const { plate } = field;
    if (!plate) return false;
    // A miss passes beside its target (`to` below).
    const r = u.size * 0.5 + 45;
    return x > plate.left - r && x < plate.right + r && y > plate.top - r && y < plate.bottom + r;
  };
  const inTheOpen = (o: Fire, t: number): Flying => {
    const here = toField(o.target, o.target.at(t));
    if (!hidden(o.target, here)) return o.target;
    let [best, least] = [o.target, Infinity];
    for (const u of units) {
      if (u.side !== o.target.side || (afb && !isFighter(u)) || (u.due ?? 0) > o.at) continue;
      const there = toField(u, u.at(t));
      const off = Math.abs(there.y - here.y);
      if (off < least && !hidden(u, there)) [best, least] = [u, off];
    }
    return best;
  };
  const landing = fires
    .map((o) => ({ ...o, lands: o.at + travel(o.shooter, o.bolt) }))
    .sort((a, b) => a.lands - b.lands);
  const shots = landing.map((fire, i): PlannedShot => {
    const { bolt, shooter, at, lands } = fire;
    const target = inTheOpen(fire, lands);
    const s = roll(100 + i) < 0.5 ? -1 : 1;
    const there = toField(target, target.at(lands));
    const dir = dirOf(target.side);
    // Not always the middle of the hull: what strikes the bow or the stern turns the ship.
    const spot = isFighter(target) || isGround(target) ? 0 : (roll(400 + i) - 0.5) * target.size * 0.5;
    const to = bolt.hit
      ? { x: there.x + dir * spot, y: there.y }
      : { x: there.x + (roll(200 + i) - 0.5) * 50, y: there.y + s * (target.size * 0.5 + 16 + roll(300 + i) * 26) };
    const gun = toField(shooter, shooter.at(at));
    const way = Math.hypot(to.x - gun.x, to.y - gun.y) || 1;
    const line = { f: (dir * (to.x - gun.x)) / way, l: (to.y - gun.y) / way };
    const { flight, march } = target;
    if (march) {
      if (bolt.hit) march.pulses.push({ t: lands, ms: 1200, f: -10, l: -s * 5, shape: "kick" });
      else march.pulses.push({ t: lands - 500, ms: 1100, f: 0, l: -s * Math.min(4, target.room), shape: "swing" });
    } else if (flight && bolt.hit) {
      const { push, twist, stun } = flight.hull;
      const force = push * k * punchOf(shooter);
      // Across the hull, away from its middle: the arm of the blow.
      const arm = clamp((spot / (target.size * 0.25)) * line.l * 1.6 + (spot / (target.size * 0.25)) * 0.55 * s, -1, 1);
      const w = isFighter(target) ? s * twist : arm * twist;
      flight.push({ t: lands, vf: line.f * force, vl: line.l * force, w, stun });
    } else if (flight && !isCapital(target) && flight.hull.push >= 20 && !(isFighter(target) && busy.has(target.key))) {
      // A light ship slips out of the line of fire on its side thrusters; heavy ones hold their course.
      const step = Math.min(isFighter(target) ? 26 * k : 16 * k, Math.max(8, target.room));
      flight.dodge({ from: lands - 620, to: lands + 260, f: 0, l: -s * step });
    }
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
  return { shots, busy };
}

// --- The entrance -----------------------------------------------------------------------------

/** From beyond the edge of the screen: the hull and its glow are out of sight there. */
export const outside = (c: Craft, field: Field) =>
  (c.side === "left" ? c.home.x : field.width - c.home.x) + c.size + 90;

/**
 * The way in: the ship comes with the speed of its voyage, coasts, and brakes on its bow thrusters
 * into its place. The heavier the ship, the longer the brake.
 */
export function entryCourse(c: Craft, field: Field, from: number, land: number) {
  const f = -outside(c, field);
  const vf = ((isCapital(c) ? 2 : 1.75) * -f) / ((land - from) / 1000);
  // Each fighter comes in on a line of its own and closes up at the end.
  const l = isFighter(c) ? between(c.key, 61, -60, 60) * scaleFor(field.width) : 0;
  const state = { f, l, vf, vl: 0 };
  return { state, orders: courseTo(state, { f: 0, l: 0 }, from, land - from, isFighter(c) ? 1 : 4) };
}

/** A wreck keeps the speed it had and gets the last blow: away from the enemy, and it starts to turn. */
export function lastBlow(c: Flying, t: number) {
  const { push, twist } = c.flight!.hull;
  const s = sign(c.key, 12);
  return {
    t,
    vf: -push * between(c.key, 11, 0.5, 0.9),
    vl: s * push * between(c.key, 13, 0.25, 0.7),
    w: s * twist * between(c.key, 14, 1.2, 2),
    stun: 0,
  };
}

