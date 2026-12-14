/*
 * Milty creator settings (R44.5d, T-0535): the pure model shared by the creator,
 * the slice-settings window, the host preview, the setup store and the lobby
 * draft sync. The camelCase keys mirror the backend `SliceSettings`
 * (`src/core/milty_slices.py`) and the stored draft field `miltySettings`
 * (`{"sliceCount", "factionCount", "bans", "sliceSettings"}`) written by the
 * creator's first draft PUT and fixed once the lobby opens (T-0534 attempt 2).
 * No React, no fetching here.
 */

/** Slice generation/balance settings; keys are the backend wire keys. */
export interface SliceSettings {
  useTiers: boolean;
  valueMin: number;
  valueMax: number;
  /** Counted as optimal R + F; a limit below 1 is off. */
  minOptimalResources: number;
  /** Counted as optimal I + F; a limit below 1 is off. */
  minOptimalInfluence: number;
  minAlphaWormholes: number;
  minBetaWormholes: number;
  minLegendaryPlanets: number;
  maxLegendaryPlanets: number;
  safePathToMecatol: number;
  highQualityAdjacent: number;
  safeCentreTile: number;
  techSpecialtyValue: number;
  tradeStationValue: number;
  entropicScarValue: number;
  equidistantMultiplier: number;
  hopesEndBonus: number;
  emelparBonus: number;
  industrexBonus: number;
  otherLegendaryBonus: number;
  /** Added amounts on the path to Mecatol (slots 0-1); negative by default. */
  supernovaOnPath: number;
  nebulaOnPath: number;
}

/** The whole stored Milty creator setting (`draft.miltySettings`). */
export interface MiltySettings {
  sliceCount: number;
  factionCount: number;
  bans: boolean;
  sliceSettings: SliceSettings;
}

/** R44.5d defaults ("Reset to Milty defaults"). */
export const SLICE_SETTINGS_DEFAULTS: SliceSettings = {
  useTiers: true,
  valueMin: 9,
  valueMax: 13,
  minOptimalResources: 3,
  minOptimalInfluence: 4,
  minAlphaWormholes: 2,
  minBetaWormholes: 2,
  minLegendaryPlanets: 1,
  maxLegendaryPlanets: 3,
  safePathToMecatol: 0,
  highQualityAdjacent: 0,
  safeCentreTile: 0,
  techSpecialtyValue: 0.5,
  tradeStationValue: 1,
  entropicScarValue: 2,
  equidistantMultiplier: 0.5,
  hopesEndBonus: 2,
  emelparBonus: 3,
  industrexBonus: 2,
  otherLegendaryBonus: 1,
  supernovaOnPath: -2,
  nebulaOnPath: -1,
};

export const MILTY_DEFAULTS: MiltySettings = {
  sliceCount: 7,
  factionCount: 9,
  bans: false,
  sliceSettings: { ...SLICE_SETTINGS_DEFAULTS },
};

export const MIN_MILTY_SLICES = 6;
export const MIN_MILTY_FACTIONS = 6;
export const MIN_MILTY_PLAYER_COUNT = 6;

const INT_KEYS = [
  "minOptimalResources",
  "minOptimalInfluence",
  "minAlphaWormholes",
  "minBetaWormholes",
  "minLegendaryPlanets",
  "maxLegendaryPlanets",
  "safePathToMecatol",
  "highQualityAdjacent",
  "safeCentreTile",
] as const;

const NUMBER_KEYS = [
  "valueMin",
  "valueMax",
  "techSpecialtyValue",
  "tradeStationValue",
  "entropicScarValue",
  "equidistantMultiplier",
  "hopesEndBonus",
  "emelparBonus",
  "industrexBonus",
  "otherLegendaryBonus",
  "supernovaOnPath",
  "nebulaOnPath",
] as const;

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

/**
 * The first validation problem of a slice-settings draft, or `null` when it
 * can be saved. Mirrors the backend `SliceSettings` invariants (value range,
 * legendary range, equidistant multiplier 0-1, non-negative counts); quality
 * counts additionally cannot exceed the slice count when one is given.
 */
export function validateSliceSettings(
  settings: SliceSettings,
  sliceCount?: number,
): string | null {
  if (typeof settings.useTiers !== "boolean") return "Use Milty tiers must be on or off.";
  for (const key of NUMBER_KEYS) {
    if (!isFiniteNumber(settings[key])) return `${key} must be a number.`;
  }
  for (const key of INT_KEYS) {
    const value = settings[key];
    if (!Number.isInteger(value)) return `${key} must be a whole number.`;
    if (value < 0) return `${key} must not be negative.`;
  }
  if (settings.valueMin > settings.valueMax) {
    return "The minimum slice value must not exceed the maximum slice value.";
  }
  if (settings.equidistantMultiplier < 0 || settings.equidistantMultiplier > 1) {
    return "The equidistant multiplier must be between 0 and 1.";
  }
  if (settings.minLegendaryPlanets > settings.maxLegendaryPlanets) {
    return "The minimum legendary count must not exceed the maximum.";
  }
  if (sliceCount !== undefined) {
    for (const key of ["safePathToMecatol", "highQualityAdjacent", "safeCentreTile"] as const) {
      if (settings[key] > sliceCount) {
        return `A slice quality count cannot exceed the slice count (${sliceCount}).`;
      }
    }
  }
  return null;
}

/**
 * A full, sane Milty setting from anything (a stored draft value, a partial
 * local edit): missing or invalid fields fall back to the Milty defaults,
 * counts stay at least 6. Used when reading drafts — older lobbies carry no
 * `miltySettings` at all and render with these defaults.
 */
export function normalizeMiltySettings(raw: unknown): MiltySettings {
  const base = MILTY_DEFAULTS;
  if (typeof raw !== "object" || raw === null) {
    return { ...base, sliceSettings: { ...base.sliceSettings } };
  }
  const record = raw as Record<string, unknown>;
  const count = (value: unknown, fallback: number, min: number): number =>
    isFiniteNumber(value) && Number.isInteger(value) && value >= min ? value : fallback;
  const rawSlice =
    typeof record.sliceSettings === "object" && record.sliceSettings !== null
      ? (record.sliceSettings as Record<string, unknown>)
      : {};
  const sliceSettings: SliceSettings = { ...base.sliceSettings };
  if (typeof rawSlice.useTiers === "boolean") sliceSettings.useTiers = rawSlice.useTiers;
  for (const key of NUMBER_KEYS) {
    if (isFiniteNumber(rawSlice[key])) sliceSettings[key] = rawSlice[key];
  }
  for (const key of INT_KEYS) {
    const value = rawSlice[key];
    if (isFiniteNumber(value) && Number.isInteger(value) && value >= 0) {
      sliceSettings[key] = value;
    }
  }
  // Keep the normalised value inside the backend invariants: a draft written
  // by the creator always satisfies them; this only guards hand-edited saves.
  const validSliceSettings =
    validateSliceSettings(sliceSettings) === null ? sliceSettings : { ...base.sliceSettings };
  return {
    sliceCount: count(record.sliceCount, base.sliceCount, MIN_MILTY_SLICES),
    factionCount: count(record.factionCount, base.factionCount, MIN_MILTY_FACTIONS),
    bans: typeof record.bans === "boolean" ? record.bans : base.bans,
    sliceSettings: validSliceSettings,
  };
}

/** Clamps the two counts into their ranges (pool/tiles maxima applied by caller). */
export function clampMiltyCounts(
  settings: MiltySettings,
  maxFactions: number,
  maxSlices: number | null,
): MiltySettings {
  const factionCeil = Math.max(MIN_MILTY_FACTIONS, maxFactions);
  const clampedSlice = Math.max(
    MIN_MILTY_SLICES,
    Math.min(Math.trunc(settings.sliceCount) || MILTY_DEFAULTS.sliceCount, maxSlices ?? Number.MAX_SAFE_INTEGER),
  );
  return {
    ...settings,
    sliceCount: clampedSlice,
    factionCount: Math.max(
      MIN_MILTY_FACTIONS,
      Math.min(Math.trunc(settings.factionCount) || MILTY_DEFAULTS.factionCount, factionCeil),
    ),
  };
}

// --- Wire types of the stateless preview (T-0534 `POST /lobby/milty/generate`) ---

export interface MiltySliceOptimal {
  resources: number;
  influence: number;
  flex: number;
}

export interface MiltySliceBreakdownRow {
  label: string;
  amount: number;
}

export interface MiltySliceFeatures {
  alpha: number;
  beta: number;
  otherWormholes: string[];
  legendary: string[];
  techSpecialties: string[];
  anomalies: string[];
}

export interface MiltySliceView {
  tiles: string[];
  value: number;
  total?: number;
  breakdown: MiltySliceBreakdownRow[];
  optimal: MiltySliceOptimal;
  features: MiltySliceFeatures;
}

export interface MiltyProposal {
  slices: MiltySliceView[];
  factions: string[];
  maxSliceCount: number;
  seed?: number | null;
}

export type MiltyReroll = "all" | "slice" | "factions";

export interface MiltyGenerateRequest {
  sliceCount: number;
  factionCount: number;
  bans: boolean;
  sliceSettings: SliceSettings;
  pax: boolean;
  factionPool: readonly string[] | null;
  slices?: string[][];
  factions?: string[];
  reroll?: MiltyReroll;
  index?: number;
}

/** Human labels of the backend breakdown rows (`slice_value` in core). */
export const BREAKDOWN_LABELS: Record<string, string> = {
  optimal: "Optimal value",
  techSpecialties: "Tech specialties",
  legendaries: "Legendaries",
  tradeStations: "Trade stations",
  entropicScars: "Entropic scars",
  supernovaOnPath: "Supernova on the path",
  nebulaOnPath: "Nebula on the path",
  equidistant: "Equidistant system",
};

export function formatMiltyValue(value: number): string {
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

export function sliceLetter(index: number): string {
  let n = index + 1;
  let letters = "";
  while (n > 0) {
    n -= 1;
    letters = String.fromCharCode(65 + (n % 26)) + letters;
    n = Math.floor(n / 26);
  }
  return letters;
}
