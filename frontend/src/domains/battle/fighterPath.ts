import { clamp, type Pose } from "./flightMath";
import type { Order } from "./flightBody";

/**
 * The course of ONE fighter (T-0904, round 2). A fighter turns by flying: its way is made of straight lines
 * and arcs of a radius that fits its speed, and its nose lies on the course all the time. Nothing turns on
 * the spot. A course is planned once; the body (`flightBody.ts`) flies it and may be thrown off it by a hit.
 */

/** A place and a heading (rad, 0 = the enemy, positive = down the screen). */
export type Spot = Pose & { psi: number };
/** A piece of the way: its length (px) and curvature (1/px, positive = the bow comes down). */
export type Leg = { len: number; bend: number };

const TAU = Math.PI * 2;
/** An angle as 0..2 pi; a hair less than a full circle is no turn at all. */
const turnOf = (a: number) => {
  const m = a - Math.floor(a / TAU) * TAU;
  return m > TAU - 1e-3 ? 0 : m;
};

/** The shortest way from `a` to `b` on arcs of the radius `r`: arc, straight line, arc. `first` = side of the first arc. */
export function curve(a: Spot, b: Spot, r: number, first?: 1 | -1): Leg[] {
  let best: Leg[] = [];
  let most = Infinity;
  for (const s1 of [1, -1] as const) {
    if (first !== undefined && s1 !== first) continue;
    for (const s2 of [1, -1] as const) {
      const df = b.f - s2 * r * Math.sin(b.psi) - (a.f - s1 * r * Math.sin(a.psi));
      const dl = b.l + s2 * r * Math.cos(b.psi) - (a.l + s1 * r * Math.cos(a.psi));
      const d = Math.hypot(df, dl);
      if (s1 !== s2 && d < 2 * r) continue;
      const line = s1 === s2 ? d : Math.sqrt(d * d - 4 * r * r);
      const psi = Math.atan2(dl, df) + (s1 === s2 ? 0 : s1 * Math.atan2(2 * r, line));
      const [u1, u2] = [turnOf(s1 * (psi - a.psi)), turnOf(s2 * (b.psi - psi))];
      const len = (u1 + u2) * r + line;
      if (len >= most) continue;
      most = len;
      best = [{ len: u1 * r, bend: s1 / r }, { len: line, bend: 0 }, { len: u2 * r, bend: s2 / r }];
    }
  }
  return best;
}

export const lengthOf = (legs: Leg[]) => legs.reduce((sum, leg) => sum + leg.len, 0);

/** A flown course: where the fighter is `ms` after its start, and when it has flown `way` px. */
export type Track = {
  ms: number;
  points: Pose[];
  at: (ms: number) => Order;
  when: (way: number) => number;
};

const STEP = 6;
/** The body stops by itself from this speed (px/s). */
const SLOW = 36;

/** Speed along the way: up to `top` on the straights, on an arc only as fast as `turn` (rad/s) allows. */
export function fly(
  start: Spot,
  legs: Leg[],
  { v0, top, turn, thrust }: { v0: number; top: number; turn: number; thrust: number },
): Track {
  const points: Spot[] = [{ ...start }];
  const [way, bends, most] = [[0], [] as number[], [top]];
  for (const { len, bend } of legs) {
    if (len < 0.5) continue;
    const n = Math.ceil(len / STEP);
    const ds = len / n;
    const v = bend === 0 ? top : Math.min(top, turn / Math.abs(bend));
    most[most.length - 1] = Math.min(most[most.length - 1], v);
    for (let i = 0; i < n; i += 1) {
      const p = points[points.length - 1];
      const psi = p.psi + (bend * ds) / 2;
      points.push({ f: p.f + ds * Math.cos(psi), l: p.l + ds * Math.sin(psi), psi: p.psi + bend * ds });
      way.push(way[way.length - 1] + ds);
      bends.push(bend);
      most.push(v);
    }
  }
  const last = points.length - 1;
  const v = most;
  v[0] = Math.max(SLOW, Math.min(v[0], v0));
  v[last] = SLOW;
  for (let i = 1; i <= last; i += 1) v[i] = Math.min(v[i], Math.sqrt(v[i - 1] ** 2 + 2 * thrust * (way[i] - way[i - 1])));
  for (let i = last - 1; i >= 0; i -= 1) v[i] = Math.min(v[i], Math.sqrt(v[i + 1] ** 2 + 2 * thrust * (way[i + 1] - way[i])));
  const time = [0];
  for (let i = 1; i <= last; i += 1) time.push(time[i - 1] + (2000 * (way[i] - way[i - 1])) / (v[i] + v[i - 1]));

  /** The piece in which `list` passes `x`, and how far into it. */
  const find = (list: number[], x: number): [number, number] => {
    let [lo, hi] = [0, last];
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      if (list[mid] <= x) lo = mid;
      else hi = mid;
    }
    return [lo, clamp((x - list[lo]) / Math.max(1e-6, list[hi] - list[lo]), 0, 1)];
  };
  return {
    ms: time[last],
    points,
    when: (s) => {
      if (last === 0) return 0;
      const [i, u] = find(way, s);
      return time[i] + (time[i + 1] - time[i]) * u;
    },
    at: (ms) => {
      const end = points[last];
      if (last === 0 || ms >= time[last]) return { f: end.f, l: end.l };
      const [i, u] = find(time, ms);
      const [a, b] = [points[i], points[i + 1]];
      const speed = v[i] + (v[i + 1] - v[i]) * u;
      const psi = a.psi + (b.psi - a.psi) * u;
      const [cos, sin] = [Math.cos(psi), Math.sin(psi)];
      const along = (v[i + 1] ** 2 - v[i] ** 2) / (2 * (way[i + 1] - way[i]));
      const across = speed * speed * bends[i];
      return {
        f: a.f + (b.f - a.f) * u,
        l: a.l + (b.l - a.l) * u,
        vf: speed * cos,
        vl: speed * sin,
        af: along * cos - across * sin,
        al: along * sin + across * cos,
        nose: psi,
        bend: speed * bends[i],
      };
    },
  };
}