/**
 * Fleet entrance timeline (T-0160, T-0904). One source for the moments `BattleFleet` waits on, the
 * flights of the director (`flightDirector.ts`) and the CSS anchors (`--arrive-at`, `--emerge-clear`).
 *
 * Space: fighters come first, pair by pair, with the escorts; then the capital ships one by one,
 * each with a long brake on its bow thrusters. All are in place after about 8 s. A faction entrance is
 * anchored to the landing of its ship and ends at most `FX_TAIL_MS` after it. The war sun comes
 * through its wormhole on the clock of its sound (`warSunEntry.ts`); the fleet holds formation
 * meanwhile, it does not wait for it (`data-emerged` is a gate of its own).
 *
 * Without the director (fast mode, faction animations reduced) `fleetFly` flies the same landings.
 *
 * Ground: defenders hold, attackers drop rank by rank (`groundDrop`); the entrance looks play on
 * touchdown and last at most `GROUND_FX_MS`.
 */

/** `fleetFly` duration, and the flight of a fighter or an escort. */
export const FLY_MS = 3400;
/** Landing of the first line; each line behind it is this much later, a ship by its phase too. */
const LINE_LAND_MS = 3300;
const LINE_GAP_MS = 220;
const PHASE_MS = 160;
/** Fighters come pair by pair: gap between two pairs, all pairs of a side within, share of the phase. */
const PAIR_GAP_MS = 260;
const PAIRS_MS = 1500;
const FIGHTER_PHASE_MS = 220;
const FIGHTER_FLY_MS = 2900;
/** The capital ships: flight of one, landing of the first and the last, longest gap between two. */
export const HEAVY_FLY_MS = 4700;
export const HEAVY_LAND_MS = [5300, 8000] as const;
/** With a war sun the others are in place when it comes out of its wormhole (`WAR_SUN.exitMs`). */
const HEAVY_LAND_SUN_MS = [4900, 6500] as const;
const HEAVY_GAP_MS = 1300;
/** The longest faction entrance ends this long after its ship landed (see the CSS anchors). */
export const FX_TAIL_MS = 400;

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
  id: string;
  asyncId: string;
  /** Rank ordinal in the formation (`--rank`). */
  rank: number;
  /** Index inside the rank (`--i`). */
  index: number;
  /** Ship phase 0..1 (`--ph`). */
  phase: number;
};

export type EntryTimes = {
  /** When each ship sets out and stands in its place (space; ms after the start). */
  of: Map<string, { from: number; land: number }>;
  /** Last ordinary ship (not a war sun) at rest in its slot; null = nobody flies in. */
  landMs: number | null;
  /** `data-entered`: the entrance rules come off, the fleet comes alive. */
  enterMs: number;
  /** The side has no unit at all: nothing flies in and there is no arrival to sound. */
  empty: boolean;
};

const ESCORTS = new Set(["ff", "dd", "ca", "gf", "mf"]);
/** Fighters, destroyers and cruisers come first; every other hull comes on its own. */
export const isHeavy = (ship: Pick<EntryShip, "asyncId">) => !ESCORTS.has(ship.asyncId);

/** Flight of every ship of a fleet in space. */
function flights(ships: EntryShip[]): EntryTimes["of"] {
  const of: EntryTimes["of"] = new Map();
  const heavy: EntryShip[] = [];
  const fighters = ships.filter((s) => s.asyncId === "ff");
  const pairGap = Math.min(PAIR_GAP_MS, PAIRS_MS / Math.max(1, Math.ceil(fighters.length / 2) - 1));
  for (const s of ships) {
    if (s.asyncId === "ws") continue;
    if (isHeavy(s)) {
      heavy.push(s);
      continue;
    }
    const i = fighters.indexOf(s);
    if (i >= 0) {
      const from = Math.floor(i / 2) * pairGap + s.phase * FIGHTER_PHASE_MS;
      of.set(s.id, { from, land: from + FIGHTER_FLY_MS + s.phase * FIGHTER_PHASE_MS });
      continue;
    }
    const land = LINE_LAND_MS + s.rank * LINE_GAP_MS + s.phase * PHASE_MS;
    of.set(s.id, { from: Math.max(0, land - FLY_MS), land });
  }
  heavy.sort((a, b) => a.rank - b.rank || a.index - b.index);
  const [first, last] = ships.some((s) => s.asyncId === "ws") ? HEAVY_LAND_SUN_MS : HEAVY_LAND_MS;
  const gap = Math.min(HEAVY_GAP_MS, (last - first) / Math.max(1, heavy.length - 1));
  heavy.forEach((s, i) => {
    const land = first + i * gap;
    of.set(s.id, { from: land - HEAVY_FLY_MS, land });
  });
  return of;
}

/** When the fleet has landed and when its entrance is over (`kind`: battle type, `attacker`: left side). */
export function entryTimes(
  ships: EntryShip[],
  kind: "space" | "ground",
  attacker: boolean,
): EntryTimes {
  const empty = ships.length === 0;
  if (kind === "ground") {
    const of: EntryTimes["of"] = new Map();
    if (!attacker) {
      const ms = Math.max(DEFENDER_HOLD_MS, DEFENDER_FX_AT_MS + GROUND_FX_MS) + MARGIN_MS;
      return { of, landMs: DEFENDER_HOLD_MS, enterMs: ms, empty };
    }
    const drops = ships.map((s) => DROP_START_MS + s.rank * DROP_RANK_MS + s.index * DROP_INDEX_MS);
    const last = drops.length > 0 ? Math.max(...drops) : 0;
    const ms = last + Math.max(DROP_MS, TOUCHDOWN_MS + GROUND_FX_MS) + MARGIN_MS;
    return { of, landMs: last + DROP_MS, enterMs: ms, empty };
  }
  const of = flights(ships);
  const landMs = of.size > 0 ? Math.max(...[...of.values()].map((f) => f.land)) : null;
  // Same margin as the ground branch: the last frame of the entrance is painted before its
  // `:not([data-entered])` rule (and every look anchored to `--arrive-at`) is taken away.
  return { of, landMs, enterMs: landMs === null ? 0 : landMs + FX_TAIL_MS + MARGIN_MS, empty };
}

/** The "settled" sound: as the last wave brakes into its slots. A war sun brings its own. */
export function arriveSoundMs(times: EntryTimes): number | null {
  return times.empty || times.landMs === null ? null : Math.max(0, times.landMs - ARRIVE_LEAD_MS);
}
