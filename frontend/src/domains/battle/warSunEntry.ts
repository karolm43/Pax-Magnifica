/**
 * The war sun comes through its wormhole (T-0904). Everything is on ONE clock, the clock of its sound
 * `warSunArrive` (0 = the first word of the warning): the sun, the wormhole and the ships that make room. Pure numbers; `WarSunArrival.tsx` plays them.
 *
 * The user's sound (28.6 s): a spoken warning 0-3.3 s, a first swell 9.5-12 s, the second part from
 * 13.5 s with its strongest moment 16.5-17.8 s, then a long fade. The battle leaves out the ten seconds
 * after the warning (`SKIP`, `battleSound.ts`): on this clock the strongest moment is at 6.5-7.8 s.
 */
export const WAR_SUN = {
  /** Space begins to bend where the wormhole will be, and goes on into its opening; the ships make room. */
  swellMs: 4_200,
  /** THE LEAD, 1.5 s after the last word: the wormhole starts to open. */
  openMs: 4_800,
  /** THE EXIT, at the strongest moment of the sound: the middle of the sun passes the opening. */
  exitMs: 7_000,
  /** From here on it is in the battle: it fires, and it can be hit. */
  gunsMs: 7_300,
  /** The wormhole collapses behind it. */
  shutMs: 9_300,
  shutForMs: 1_300,
  /** An early roll or a choice of the viewer: the clock goes to this moment at once. */
  rushMs: 4_200,
  /** The fallback sound has no warning: without the user's file the clock starts here. */
  shortMs: 3_600,
} as const;

/**
 * May the war suns of this battle hurry (user decision 2026-12-24)? Only their owner cuts the entrance
 * short: whoever brings a war sun may listen to the whole warning, whatever the other player does. A bot
 * rolls at once, so its roll does not count: there the human opponent's roll does. Suns on both sides
 * share one sound and wait for every human owner. The answer is the same for every viewer.
 */
export function sunsHurry(sides: { hasSun: boolean; human: boolean; rolled: boolean }[]): boolean {
  const owners = sides.filter((s) => s.hasSun && s.human);
  const humans = sides.filter((s) => s.human);
  return (owners.length ? owners : humans.length ? humans : sides).every((s) => s.rolled);
}

/** The first glimpse of the sun, a dark point at the far end of the funnel. */
const GLIMPSE_MS = WAR_SUN.openMs + 450;
/** Its size at the far end and as it passes the opening (share of its full size). */
const FAR = 0.1;
const NEAR = 0.88;
/** Way from the far end to the middle of the mouth (slots; `DEEP` of `wormholeArt.ts`). */
const DEPTH = 0.29;
/** Speed through the opening (slots per second), and the shape of the one long brake after it. */
const SPEED = 0.36;
const BRAKE = 2.6;
/** It comes a little from above: px down for each px forward. The funnel points the same way. */
export const SLOPE = 0.2;

/** How far behind the place of the sun the middle of the wormhole opens (px): `room` = way to the edge of
 *  the field, and the whole mouth stays on the field. */
export const gateDistance = (slot: number, room: number) =>
  Math.max(0.3 * slot, Math.min(0.85 * slot, room - 0.7 * slot));

/** From `a` to `b` while u goes 0..1, leaving with slope `da` and arriving with `db`. */
const hermite = (a: number, b: number, da: number, db: number, u: number) =>
  a + u * (da + u * (3 * (b - a) - 2 * da - db + u * (2 * (a - b) + da + db)));

const brakeMs = (slot: number, distance: number) => ((BRAKE * distance) / (SPEED * slot)) * 1000;

export type SunPose = {
  /** px from its place, forward and down (<= 0). */
  x: number;
  y: number;
  scale: number;
  /** Light on it: dark in the funnel, lit by the edge as it passes, then 1. */
  light: number;
  /** How hard it brakes (0..1). */
  brake: number;
};

/** The sun on its way: small and dark at the far end, growing towards us, then the long brake. */
export function sunAt(ms: number, slot: number, distance: number): SunPose {
  const braking = brakeMs(slot, distance);
  const u = Math.min(1, Math.max(0, (ms - WAR_SUN.exitMs) / braking));
  const left = (1 - u) ** BRAKE;
  if (ms >= WAR_SUN.exitMs) {
    const out = ms - WAR_SUN.exitMs;
    return {
      x: -distance * left,
      y: -SLOPE * distance * left,
      scale: 1 - (1 - NEAR) * left,
      light: 1 + 0.6 * Math.exp(-out / 900) * (1 - u) - 0.8 * Math.exp(-out / 260),
      brake: u < 1 ? (1 - u) ** (BRAKE - 2) : 0,
    };
  }
  const span = WAR_SUN.exitMs - GLIMPSE_MS;
  const v = Math.min(1, Math.max(0, (ms - GLIMPSE_MS) / span));
  const x = -distance + hermite(-DEPTH, 0, 0.02, (SPEED * span) / 1000, v) * slot;
  // The growth goes over into the brake without a step.
  const growth = (((1 - NEAR) * BRAKE) / NEAR) * (span / braking);
  return {
    x,
    y: SLOPE * x,
    scale: Math.exp(hermite(Math.log(FAR), Math.log(NEAR), 1.8, growth, v)),
    light: 0.12 + 0.68 * v ** 4,
    brake: 0,
  };
}

/** The sun can be seen from here on. */
export const sunSeenMs = GLIMPSE_MS;
/** The sun stands in its place. */
export const sunRestMs = (slot: number, distance: number) => WAR_SUN.exitMs + brakeMs(slot, distance);

/** Clock of one arrival: `s` ms of the scene at the time `t`, running at `rate`. */
export type SunClock = { t: number; s: number; rate: number };
export const sceneMs = (clock: SunClock, now: number) => clock.s + (now - clock.t) * clock.rate;
/** The time at which the scene reaches `s`. */
export const timeOf = (clock: SunClock, s: number) => clock.t + (s - clock.s) / clock.rate;
