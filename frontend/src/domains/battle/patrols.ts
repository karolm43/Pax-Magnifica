import {
  between,
  clamp,
  dirOf,
  HOME,
  isCapital,
  isFighter,
  limits,
  sign,
  type Craft,
  type Field,
  type Pose,
} from "./flightMath";
import { hullOf, type Order } from "./flightBody";
import { curve, fly, type Track } from "./fighterPath";

/**
 * What the ships do between the volleys: orders by the clock of their side, the drill of a fleet that
 * holds together (T-0904, decision 2). Capital ships keep their station with a slow drift, escorts
 * change place now and then, fighters stay near the capital ship they cover and change place one by one. How a ship carries it out is the business of its hull (`flightBody.ts`).
 */
export type Station = (clock: number) => Order;

/** Which spot of a list of spots a ship is told to hold now: every `period` it gets the next one. */
const spotNo = (clock: number, period: number, phase: number) => Math.floor((clock + phase) / period);

/** Capital ships: a nudge of the thrusters, a long coast, a nudge against it - a few px, all the time. */
function holdStation(craft: Craft, field: Field): Station {
  const { key } = craft;
  const room = limits(craft, craft.home, field, craft.size / 2 + 4);
  const reach = Math.min(10, craft.room);
  const period = between(key, 1, 7000, 10_500);
  const phase = between(key, 2, 0, period);
  return (clock) => {
    const n = spotNo(clock, period, phase);
    if (n <= 0) return { ...HOME, power: 0.3, top: 5 };
    const out = n % 2 === 0 ? 1 : -1;
    return {
      f: clamp(out * reach * between(`${key}#${n}`, 3, 0.3, 1), -room.back, room.front),
      l: clamp(sign(`${key}#${n}`, 4) * reach * between(`${key}#${n}`, 5, 0.3, 1), -room.up, room.down),
      power: 0.3,
      top: 4,
    };
  };
}

/** Escorts change place rarely, one after the other, in one smooth move each. */
function screenLine(craft: Craft, field: Field): Station {
  const { key } = craft;
  const room = limits(craft, craft.home, field, craft.size / 2 + 4);
  const reach = craft.room * 0.9;
  const period = between(key, 1, 9500, 15_000);
  const phase = between(key, 2, 0, period * 0.8);
  const top = hullOf(craft).top * 0.5;
  return (clock) => {
    const n = spotNo(clock, period, phase);
    if (n <= 0) return { ...HOME, power: 0.6, top };
    const spot = `${key}#${n}`;
    const out = n % 2 === 1;
    return {
      f: out
        ? Math.min(room.front, reach * between(spot, 3, 0.5, 1))
        : -Math.min(room.back, reach * between(spot, 3, 0, 0.5)),
      l: clamp(reach * between(spot, 4, 0.35, 1) * (out ? sign(key, 5) : -sign(key, 5)), -room.up, room.down),
      power: 0.6,
      top,
    };
  };
}

/** Every fighter changes its place once in this time (ms), pair by pair, wing by wing. */
const TURN_MS = 14_000;
const PAIR_MS = 2300;
const WING_MS = 1700;
/** A turn in the quiet: radius (px on the reference field), turn rate (rad/s) and thrust. */
const RADIUS = 115;
const TURN = 1.6;
const THRUST = 260;

/**
 * A fighter of a loose wing. It waits near the capital ship its wing covers, never quite still; when its
 * moment comes it peels off, flies a curve of its own out in front of the line and comes in from behind to
 * its next place. The others follow in their own time, so a wing moves over bit by bit, not as one body.
 */
function looseWing(craft: Craft, field: Field, k: number): Station {
  const { squad, key, home } = craft;
  if (!squad) return () => ({ ...HOME });
  const dir = dirOf(craft.side);
  const { wards, no, index, reach } = squad;
  const box = limits(craft, home, field, craft.size / 2 + 8);
  const inside = (p: Pose): Pose => ({ f: clamp(p.f, -box.back, box.front), l: clamp(p.l, -box.up, box.down) });
  const slot = { x: home.x - squad.home.x, y: home.y - squad.home.y };

  /** Its place during turn `n`: around the post of the wing, wider and less even than in formation. */
  const spotOf = (n: number): Pose => {
    if (n <= 0) return HOME;
    const row = wards.length ? Math.floor(no / wards.length) : 0;
    const beside = row === 0 ? 0 : (row % 2 === 1 ? 1 : -1) * Math.ceil(row / 2) * (reach * 2 + 10);
    const post = wards.length ? wards[(no + n) % wards.length].post : squad.home;
    const seed = `${key}#${n}`;
    return inside({
      f: dir * (post.x + slot.x * 1.4 - home.x) + between(seed, 3, -14, 14) * k,
      l: post.y + slot.y * 1.4 + beside - home.y + between(seed, 4, -14, 14) * k,
    });
  };
  const leaveAt = (n: number) =>
    (n - 1) * TURN_MS + 1200 + no * WING_MS + Math.floor(index / 2) * PAIR_MS + (index % 2) * 450 + between(`${key}#${n}`, 5, 0, 600);

  const tours = new Map<number, Track>();
  const tourOf = (n: number): Track => {
    const known = tours.get(n);
    if (known !== undefined) return known;
    const seed = `${key}#${n}`;
    const [a, b] = [{ ...spotOf(n - 1), psi: 0 }, { ...spotOf(n), psi: 0 }];
    const way = b.l - a.l;
    const far = Math.abs(way) > 150 * k;
    const gate = { ...b, f: Math.max(-box.back, b.f - 40 * k) };
    // The first course that stays in the free field; in a narrow one the course that leaves it least.
    let found: Track | null = null;
    let least = Infinity;
    const pref = far ? Math.sign(way) : sign(seed, 6);
    for (const [s, q] of [[pref, 1], [-pref, 1], [pref, 0.7], [-pref, 0.7], [pref, 0.45], [-pref, 0.45]]) {
      if (least < 5 || (far && s !== pref)) continue;
      const r = RADIUS * q * k;
      // Along the line to a new post, or a wide loop in front of the present one.
      const mid = far
        ? { f: Math.max(a.f, b.f) + between(seed, 7, 50, 120) * k, l: a.l + way * between(seed, 8, 0.35, 0.6), psi: (s * Math.PI) / 2 }
        : { f: a.f + between(seed, 7, 1, 1.5) * r, l: a.l + s * between(seed, 8, 1.2, 1.9) * r, psi: s * between(seed, 9, 1.6, 2.2) };
      const legs = [...curve(a, mid, r), ...curve(mid, gate, r), { len: b.f - gate.f, bend: 0 }];
      const track = fly(a, legs, { v0: 0, top: between(seed, 10, 165, 235) * k, turn: TURN, thrust: THRUST * k });
      const off = Math.max(...track.points.map((p) => Math.hypot(p.f - inside(p).f, p.l - inside(p).l)));
      if (off < least) [found, least] = [track, off];
    }
    if (tours.size > 3) tours.clear();
    tours.set(n, found!);
    return found!;
  };

  const [pf, pl] = [between(key, 3, 0, 6.28), between(key, 4, 0, 6.28)];
  const [tf, tl] = [between(key, 11, 6500, 9500), between(key, 12, 7500, 11_500)];
  return (clock) => {
    let n = Math.max(0, Math.floor(clock / TURN_MS));
    if (clock >= leaveAt(n + 1)) n += 1;
    if (n > 0 && clock >= leaveAt(n)) {
      const track = tourOf(n);
      const ms = clock - leaveAt(n);
      if (ms < track.ms) return { ...track.at(ms), power: 1.4 };
    } else if (n > 0) n -= 1;
    const spot = spotOf(n);
    return {
      f: spot.f + 5 * Math.sin((clock / tf) * 6.28 + pf),
      l: spot.l + 7 * Math.sin((clock / tl) * 6.28 + pl),
      power: 0.5,
      top: 105,
    };
  };
}

export function stationOf(craft: Craft, field: Field, k: number): Station {
  if (isFighter(craft)) return looseWing(craft, field, k);
  return isCapital(craft) || hullOf(craft).push < 20 ? holdStation(craft, field) : screenLine(craft, field);
}
