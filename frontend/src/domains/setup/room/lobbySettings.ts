/*
 * Lobby room house settings (R28/R41/R44/R58, user decisions 2026-12-13) — types and
 * constants shared by the setup store, the lobby sync (`setupSync.ts`) and the room hook.
 *
 * Defaults: 10 VP, random first speaker, undo for everyone, clock Off, no faction pool
 * limit (`null` = all playable), draw two off.
 *
 * `speakerIndex` is an index into the `players` array of the new-game request (request
 * order), NOT a table position (`seating_order`) — that is the backend contract (T-0467).
 */

/** Victory-point targets offered in the lobby (`vps_to_win`, T-0467). */
export const VP_OPTIONS = [10, 12, 14] as const;
export type VpOption = (typeof VP_OPTIONS)[number];
export const DEFAULT_VPS_TO_WIN: VpOption = 10;
export const isVpOption = (value: unknown): value is VpOption =>
  typeof value === "number" && (VP_OPTIONS as readonly number[]).includes(value);

/** Per-game undo policy (`undo_policy`, T-0468). */
export type UndoPolicy = "everyone" | "host" | "off";
export const UNDO_POLICIES: readonly { value: UndoPolicy; label: string }[] = [
  { value: "everyone", label: "Everyone" },
  { value: "host", label: "Host only" },
  { value: "off", label: "Off" },
];
export const DEFAULT_UNDO_POLICY: UndoPolicy = "everyone";
export const isUndoPolicy = (value: unknown): value is UndoPolicy =>
  value === "everyone" || value === "host" || value === "off";

/** First speaker: `null` = random draw (official), else an index into `players`. */
export type SpeakerIndex = number | null;
export const DEFAULT_SPEAKER_INDEX: SpeakerIndex = null;

/** Chess-clock payload of `POST /game/new` (`chess_clock`, R58.1). */
export interface ChessClockRequest {
  total_minutes: number;
  increment_seconds: number;
}

/** Time-limit presets (user decision 2026-12-13). `Custom` uses the two custom fields. */
export type TimePresetId = "off" | "blitz" | "standard" | "relaxed" | "custom";

export interface TimePreset {
  id: TimePresetId;
  label: string;
  /** pool/increment of the preset; `null` for Off (no clock) and Custom (user values) */
  clock: ChessClockRequest | null;
}

export const TIME_PRESETS: readonly TimePreset[] = [
  { id: "off", label: "Off", clock: null },
  { id: "blitz", label: "Blitz", clock: { total_minutes: 60, increment_seconds: 30 } },
  { id: "standard", label: "Standard", clock: { total_minutes: 120, increment_seconds: 60 } },
  { id: "relaxed", label: "Relaxed", clock: { total_minutes: 240, increment_seconds: 120 } },
  { id: "custom", label: "Custom", clock: null },
];

export const isTimePresetId = (value: unknown): value is TimePresetId =>
  TIME_PRESETS.some((preset) => preset.id === value);

/**
 * The clock as chosen in the lobby: a preset plus the Custom values (minutes 1–1440,
 * increment 0–3600 s, the backend's `ChessClockConfig` ranges). The custom fields are
 * kept while another preset is selected, so flipping back to Custom restores them.
 */
export interface ClockSettings {
  preset: TimePresetId;
  customMinutes: number;
  customIncrementSeconds: number;
}

export const CUSTOM_CLOCK_DEFAULTS = { minutes: 120, incrementSeconds: 60 } as const;
export const DEFAULT_CLOCK: ClockSettings = {
  preset: "off",
  customMinutes: CUSTOM_CLOCK_DEFAULTS.minutes,
  customIncrementSeconds: CUSTOM_CLOCK_DEFAULTS.incrementSeconds,
};

export const clampClockMinutes = (value: number): number =>
  Math.min(1440, Math.max(1, Math.trunc(value) || 1));
export const clampClockIncrement = (value: number): number =>
  Math.min(3600, Math.max(0, Math.trunc(value) || 0));

/** Normalises a (partial) clock choice: valid preset, custom values clamped. */
export function normalizeClock(clock: Partial<ClockSettings>): ClockSettings {
  return {
    preset: isTimePresetId(clock.preset) ? clock.preset : DEFAULT_CLOCK.preset,
    customMinutes: clampClockMinutes(clock.customMinutes ?? CUSTOM_CLOCK_DEFAULTS.minutes),
    customIncrementSeconds: clampClockIncrement(
      clock.customIncrementSeconds ?? CUSTOM_CLOCK_DEFAULTS.incrementSeconds,
    ),
  };
}

/**
 * The `chess_clock` to send for a clock choice, or `null` when Off (the request builder
 * then omits the field, T-0473: a lobby game without a clock).
 */
export function resolveClock(clock: ClockSettings): ChessClockRequest | null {
  const normalized = normalizeClock(clock);
  if (normalized.preset === "off") return null;
  if (normalized.preset === "custom") {
    return {
      total_minutes: normalized.customMinutes,
      increment_seconds: normalized.customIncrementSeconds,
    };
  }
  const preset = TIME_PRESETS.find((p) => p.id === normalized.preset);
  return preset?.clock ? { ...preset.clock } : null;
}

/** The preset a resolved clock belongs to (Custom when it matches no named preset). */
export function presetForClock(clock: ChessClockRequest | null): TimePresetId {
  if (clock === null) return "off";
  const hit = TIME_PRESETS.find(
    (p) =>
      p.clock?.total_minutes === clock.total_minutes &&
      p.clock.increment_seconds === clock.increment_seconds,
  );
  return hit ? hit.id : "custom";
}

/** Host's random faction pool: faction ids, or `null` = all playable (T-0469). */
export type FactionPool = readonly string[] | null;
export const DEFAULT_FACTION_POOL: FactionPool = null;
export const DEFAULT_DRAW_TWO = false;

/** Every lobby setting the room edits, with the defaults above. */
export interface LobbySettings {
  vpsToWin: VpOption;
  speakerIndex: SpeakerIndex;
  undoPolicy: UndoPolicy;
  clock: ClockSettings;
  factionPool: FactionPool;
  drawTwo: boolean;
}

export const DEFAULT_LOBBY_SETTINGS: LobbySettings = {
  vpsToWin: DEFAULT_VPS_TO_WIN,
  speakerIndex: DEFAULT_SPEAKER_INDEX,
  undoPolicy: DEFAULT_UNDO_POLICY,
  clock: { ...DEFAULT_CLOCK },
  factionPool: DEFAULT_FACTION_POOL,
  drawTwo: DEFAULT_DRAW_TWO,
};

/** Normalises a faction pool from the wire/store: distinct non-empty ids, or `null`. */
export function normalizeFactionPool(pool: unknown): FactionPool {
  if (pool === null || pool === undefined) return null;
  if (!Array.isArray(pool)) return null;
  const ids = [...new Set(pool.filter((id): id is string => typeof id === "string" && id !== ""))];
  return ids.length > 0 ? ids : null;
}
