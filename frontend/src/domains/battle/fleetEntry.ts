/**
 * Fleet entrance timeline (T-0160). One source for the moments `BattleFleet` waits on; the CSS
 * waves in `BattleOverlay.module.css` use the same numbers (`--fly-at`, `--arrive-at`, `fleetFly`).
 *
 * Space: every ship but the war sun flies in once, off-screen -> its slot, in waves:
 *   start = rank * 0.32 s + phase * 0.16 s, flight 3.4 s, landing = start + 3.4 s.
 * The faction entrances are anchored to that landing and end at most `FX_TAIL_MS` after it; the
 * fleet "comes alive" (rank sway, manoeuvres) one `MARGIN_MS` later, so the last frame is painted.
 * The war sun emerges from its wormhole on its own 10 s clock (`emerge*`); it no longer holds the
 * rest of the fleet still - it has its own gate (`data-emerged`).
 *
 * Ground: defenders hold, attackers drop rank by rank (`groundDrop`); the entrance looks play on
 * touchdown and last at most `GROUND_FX_MS`.
 */

/** `fleetFly` duration. */
export const FLY_MS = 3400;
/** Wave delay per rank (front rank 0 first). */
export const WAVE_RANK_MS = 320;
/** Wave delay per unit of ship phase (`phaseOf`, 0..1): ships of one rank do not move as one body. */
export const WAVE_PHASE_MS = 160;
/** The longest faction entrance ends this long after its ship landed (see the CSS anchors). */
export const FX_TAIL_MS = 400;
/** War sun emergence (`emergeLeft/Right`, `emergeSlide`, `portalOpen`: 10 s) plus a margin. */
export const EMERGE_MS = 10400;
/** Moment the war sun has slid into its slot (82 % of `emerge*`): its arrival sound. */
export const EMERGE_LAND_MS = 8200;

/** `emergeLeft/Right` slide: it starts at the 34 % stop and lands at the 82 % stop. */
export const EMERGE_SLIDE_STOPS = [0.34, 0.82] as const;
/** The emergence curve (`cubic-bezier(0.3, 0.1, 0.2, 1)`, applied per keyframe segment). */
export const EMERGE_CURVE = [0.3, 0.1, 0.2, 1] as const;
/** Share of the sprite still behind the forge opening at the two slide stops (mask edge, T-0168). */
export const EMERGE_HIDDEN = [0.92, 0.1] as const;

/** CSS `cubic-bezier(x1, y1, x2, y2)` at time fraction `x` (bisection on the curve parameter). */
export function cubicBezierAt(x: number, [x1, y1, x2, y2]: readonly number[]): number {
  const coord = (s: number, a: number, b: number) => 3 * (1 - s) ** 2 * s * a + 3 * (1 - s) * s ** 2 * b + s ** 3;
  let lo = 0;
  let hi = 1;
  for (let i = 0; i < 60; i += 1) {
    const mid = (lo + hi) / 2;
    if (coord(mid, x1, x2) < x) lo = mid;
    else hi = mid;
  }
  return coord((lo + hi) / 2, y1, y2);
}

/**
 * Moment the war sun's centre clears the forge opening: the hidden share of the sprite (eased from
 * `EMERGE_HIDDEN[0]` to `[1]` over the slide) reaches one half. The Prototype War Sun's corona, II ring,
 * II gantry/slag and I glare start here (CSS `--emerge-clear`, T-0168), on arrival as in T-0160.
 */
export function emergeClearMs(): number {
  const [from, to] = EMERGE_SLIDE_STOPS;
  const [start, end] = EMERGE_HIDDEN;
  const target = (start - 0.5) / (start - end); // eased progress at which half the sprite is out
  let lo = 0;
  let hi = 1;
  for (let i = 0; i < 60; i += 1) {
    const mid = (lo + hi) / 2;
    if (cubicBezierAt(mid, EMERGE_CURVE) < target) lo = mid;
    else hi = mid;
  }
  return (from + ((lo + hi) / 2) * (to - from)) * (EMERGE_MS - 400);
}

export const EMERGE_CLEAR_MS = emergeClearMs();

/** Ground attackers: `groundDrop` starts at 0.5 s + rank * 0.35 s + index * 0.14 s and lasts 1.15 s. */
export const DROP_START_MS = 500;
export const DROP_RANK_MS = 350;
export const DROP_INDEX_MS = 140;
export const DROP_MS = 1150;
/**
 * Touchdown: the hull reaches the ground at the 90 % stop of `groundDrop` (0.9 * 1.15 s). The
 * entrance looks start a hair earlier (`--inf-at` = drop start + 1 s) - the dust meets the hull.
 */
export const TOUCHDOWN_MS = (DROP_MS * 9) / 10;
/** Longest ground entrance look after touchdown (`pdPeel` 1.6 s; dust 1.3 s, roots 1.5 s). */
export const GROUND_FX_MS = 1600;
/** Defender looks start at 0.5 s (`--inf-at`, `--pd-at`); `groundHold` lasts 0.9 s. */
export const DEFENDER_FX_AT_MS = 500;
export const DEFENDER_HOLD_MS = 900;
/** Small margin so the last frame of an animation is painted before its rule is removed. */
export const MARGIN_MS = 200;
/** The settle sound leads the landing by this much: the hull is already braking into its slot. */
export const ARRIVE_LEAD_MS = 400;

export type EntryShip = {
  asyncId: string;
  /** Rank ordinal in the formation (`--rank`). */
  rank: number;
  /** Index inside the rank (`--i`). */
  index: number;
  /** Ship phase 0..1 (`--ph`). */
  phase: number;
};

export type EntryTimes = {
  /** Last ordinary ship (not a war sun) at rest in its slot; null = nobody flies in. */
  landMs: number | null;
  /** `data-entered`: the entrance rules come off, the fleet comes alive. */
  enterMs: number;
  /** `data-emerged`: the war sun emergence is over (= `enterMs` without a war sun). */
  emergeMs: number;
  /** The side has no unit at all: nothing flies in and there is no arrival to sound. */
  empty: boolean;
};

/** Landing of one ship flying in (`fleetFly` end). */
export function landingMs(ship: Pick<EntryShip, "rank" | "phase">): number {
  return ship.rank * WAVE_RANK_MS + ship.phase * WAVE_PHASE_MS + FLY_MS;
}

/** When the fleet has landed and when its entrance is over (`kind`: battle type, `attacker`: left side). */
export function entryTimes(
  ships: EntryShip[],
  kind: "space" | "ground",
  attacker: boolean,
): EntryTimes {
  const empty = ships.length === 0;
  if (kind === "ground") {
    if (!attacker) {
      const ms = Math.max(DEFENDER_HOLD_MS, DEFENDER_FX_AT_MS + GROUND_FX_MS) + MARGIN_MS;
      return { landMs: DEFENDER_HOLD_MS, enterMs: ms, emergeMs: ms, empty };
    }
    const drops = ships.map((s) => DROP_START_MS + s.rank * DROP_RANK_MS + s.index * DROP_INDEX_MS);
    const last = drops.length > 0 ? Math.max(...drops) : 0;
    const ms = last + Math.max(DROP_MS, TOUCHDOWN_MS + GROUND_FX_MS) + MARGIN_MS;
    return { landMs: last + DROP_MS, enterMs: ms, emergeMs: ms, empty };
  }
  const fliers = ships.filter((s) => s.asyncId !== "ws");
  const warSun = fliers.length < ships.length;
  const landMs = fliers.length > 0 ? Math.max(...fliers.map(landingMs)) : null;
  // Same margin as the ground branch: the last frame of the entrance is painted before its
  // `:not([data-entered])` rule (and every look anchored to `--arrive-at`) is taken away.
  const enterMs =
    landMs === null ? (warSun ? EMERGE_MS : 0) : landMs + FX_TAIL_MS + MARGIN_MS;
  return { landMs, enterMs, emergeMs: warSun ? Math.max(EMERGE_MS, enterMs) : enterMs, empty };
}

/** The heavy "settled" sound: as the last wave brakes into its slots (or the war sun is out). */
export function arriveSoundMs(times: EntryTimes): number | null {
  // An empty side has nothing to land: no heavy settle out of nowhere.
  if (times.empty) return null;
  return times.landMs === null ? EMERGE_LAND_MS : Math.max(0, times.landMs - ARRIVE_LEAD_MS);
}
