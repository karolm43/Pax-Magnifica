import {
  aboveTable,
  between,
  clamp,
  HOME,
  limits,
  seeded,
  sign,
  smooth,
  type Craft,
  type Field,
  type Pose,
} from "./flightMath";

/**
 * Infantry and mechs: they walk, they have no inertia and never turn (T-0154). A march is a track of
 * planned knots, a patrol from cover to cover between the volleys, and short pulses on top of both.
 * The ships are bodies with mass instead: `flightBody.ts`.
 */

// --- Tracks: a planned way with a beginning and an end -----------------------------------------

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

/** A short disturbance on top of a march: evasion, the push of a hit. */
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

// --- Between the volleys -----------------------------------------------------------------------

/** Ground troops move from cover to cover this long (ms), and wait there `GROUND_WAIT_MS`. */
export const GROUND_MOVE_MS = { gf: 1150, mf: 1900 } as const;
const GROUND_WAIT_MS = [2600, 4600] as const;

/**
 * Infantry moves from cover to cover, mechs take a few heavy steps; nobody slides or tilts. Calm on
 * purpose (T-0154): long, smooth moves, a short way, a small step bob, and mechs heavier still.
 */
export function groundPatrol(craft: Craft, field: Field): (ms: number) => Pose {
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

// --- The march of one unit ---------------------------------------------------------------------

/** The place in the formation moved: the old offset fades out within this time. */
const GLIDE_MS = 1150;
/** Ground troops take their time: they advance and fall back calmly (T-0154). */
const PUSH_MS = 1250;
export const GROUND_FALL_BACK_MS = 1800;

/** Where one infantry or mech is and will be. */
export class March {
  track: Track | null = null;
  pulses: Pulse[] = [];
  private patrol: (ms: number) => Pose;
  private glide: { t: number; f: number; l: number } | null = null;
  private fallen: Pose | null = null;

  /** `since` = the clock of its side since it left its place (ms), null = it waits in formation. */
  constructor(
    private craft: Craft,
    private field: Field,
    private since: (t: number) => number | null,
  ) {
    this.patrol = groundPatrol(craft, field);
  }

  at(t: number): Pose {
    if (this.fallen) return this.fallen;
    let base = HOME;
    if (this.track && t >= trackStart(this.track)) {
      if (t < trackEnd(this.track)) base = sampleTrack(this.track, t);
    } else {
      const ms = this.since(t);
      if (ms !== null) base = this.patrol(ms);
    }
    for (const p of this.pulses) {
      const add = samplePulse(p, t);
      if (add) base = { f: base.f + add.f, l: base.l + add.l };
    }
    const pose = aboveTable(this.craft, this.field, base);
    if (!this.glide) return pose;
    const w = 1 - smooth((t - this.glide.t) / GLIDE_MS);
    // Sideways bulge: the gap is closed in a curve, not on a rail.
    const bow = Math.sin(Math.PI * w) * 0.22 * (seeded(this.craft.key, 51) < 0.5 ? -1 : 1);
    return {
      f: pose.f + this.glide.f * w - this.glide.l * bow,
      l: pose.l + this.glide.l * w + this.glide.f * bow,
    };
  }

  /** The formation or the field changed; the unit walks on from where it is (`f`/`l` = how far its place moved). */
  move(craft: Craft, field: Field, t: number, f: number, l: number) {
    const was = this.at(t);
    this.craft = craft;
    this.field = field;
    this.patrol = groundPatrol(craft, field);
    this.glide = null;
    const now = this.at(t);
    const gap = { f: was.f + f - now.f, l: was.l + l - now.l };
    if (Math.abs(gap.f) + Math.abs(gap.l) > 1) this.glide = { t, ...gap };
  }

  private knot(t: number): Knot {
    const [a, b] = [this.at(t), this.at(t + 30)];
    return { t, f: a.f, l: a.l, vf: (b.f - a.f) / 0.03, vl: (b.l - a.l) / 0.03 };
  }

  /** Back to the place in the formation within `ms`. */
  goHome(t: number, ms: number) {
    const start = this.knot(t);
    const brake = ms < 700 ? 0.3 : 1;
    this.track = {
      knots: [
        { ...start, vf: start.vf * brake, vl: start.vl * brake },
        { t: t + ms, f: 0, l: 0, vf: 0, vl: 0 },
      ],
    };
  }

  /** Rush out, drop to fire between `first` and `last`, fall back. */
  assault(now: number, first: number, last: number) {
    const { craft, field } = this;
    const room = limits(craft, craft.home, field, craft.size / 2 + 6).front;
    const f = Math.min(craft.asyncId === "mf" ? 14 : between(craft.key, 23, 40, 70), room);
    const l = sign(craft.key, 24) * Math.min(16, craft.room);
    this.track = {
      knots: [
        this.knot(Math.max(now, first - PUSH_MS)),
        { t: first - 250, f, l: l * 0.4, vf: 0, vl: 0 },
        { t: last + 400, f, l, vf: 0, vl: 0 },
        { t: last + GROUND_FALL_BACK_MS, f: 0, l: 0, vf: 0, vl: 0 },
      ],
    };
  }

  /** The field is won: a slow advance, a moment there, and back into line. */
  victory(now: number) {
    const { craft, field } = this;
    const f = Math.min(60, limits(craft, craft.home, field, craft.size / 2 + 6).front);
    const l = sign(craft.key, 10) * Math.min(12, craft.room);
    const t = now + between(craft.key, 7, 900, 1700);
    this.track = {
      knots: [
        this.knot(now),
        { t, f: 0, l: 0, vf: 0, vl: 0 },
        { t: t + 2800, f: f * 0.94, l, vf: 12, vl: 0 },
        { t: t + 4400, f, l, vf: 0, vl: 0 },
        { t: t + 8000, f: 0, l: 0, vf: 0, vl: 0 },
      ],
    };
  }

  /** Infantry and mechs fall where they stand. */
  fall(t: number) {
    this.fallen = this.at(t);
  }
}
