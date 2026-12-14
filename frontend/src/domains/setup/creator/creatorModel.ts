/*
 * Pure helpers of the lobby creator (R44.5c, T-0533): the value the creator edits,
 * the local rules (Milty seats six, a shrunken table clamps the fixed speaker, map
 * modes), and the read-only settings summary the lobby shows everyone. No React
 * here — `LobbyCreator.tsx` wires these to controls, `SettingsColumn.tsx` renders
 * the summary lines.
 */
import { MAX_PLAYERS, RANDOM_MAP, type FactionMode, type LobbyType } from "../useSetupStore";
import {
  resolveClock,
  UNDO_POLICIES,
  type ClockSettings,
  type FactionPool,
  type SpeakerIndex,
  type UndoPolicy,
  type VpOption,
} from "../room/lobbySettings";

/** Everything the creator edits in one value (game settings + lobby facts). */
export interface CreatorValue {
  lobbyName: string;
  listed: boolean;
  lobbyType: LobbyType;
  factionMode: FactionMode;
  playerCount: number;
  pax: boolean;
  paxShardCopies: number;
  vpsToWin: VpOption;
  undoPolicy: UndoPolicy;
  clock: ClockSettings;
  factionPool: FactionPool;
  drawTwo: boolean;
  mapString: string;
  speakerIndex: SpeakerIndex;
}

/** Shown next to every field frozen when the lobby opened (R44.5c). */
export const FIXED_REASON = "Fixed when the lobby opened.";

/**
 * The invariants between the creator's fields (R44.5c, T-0533 attempt 2): Milty has
 * no faction mode (reset to "choose") and no map/speaker choice of its own (the
 * neutral defaults); random factions cannot combine with draw-two. Applied when
 * the creator initializes and again on submit, so no path can smuggle either in.
 */
export function normalizeCreatorValue(value: CreatorValue): CreatorValue {
  if (value.lobbyType === "milty") {
    return {
      ...value,
      factionMode: "choose",
      mapString: "",
      speakerIndex: null,
      drawTwo: false,
    };
  }
  return value.factionMode === "random" && value.drawTwo
    ? { ...value, drawTwo: false }
    : value;
}

/** The player count a lobby type seats: Milty is fixed at six (R44.5c). */
export function playerCountForLobbyType(lobbyType: LobbyType, current: number): number {
  return lobbyType === "milty" ? MAX_PLAYERS : current;
}

/** A fixed speaker past the last seat of a shrunken table falls back to Random. */
export function clampSpeakerIndex(speakerIndex: SpeakerIndex, playerCount: number): SpeakerIndex {
  return speakerIndex !== null && speakerIndex >= playerCount ? null : speakerIndex;
}

/** Map source of a stored map string: empty = default layout, `random` = drawn. */
export type MapMode = "default" | "random" | "custom";

export function mapModeOf(mapString: string): MapMode {
  const trimmed = mapString.trim();
  return trimmed === RANDOM_MAP ? "random" : trimmed ? "custom" : "default";
}

/** The map string a mode stores (Custom keeps the typed text). */
export function mapStringForMode(mode: MapMode, current: string): string {
  if (mode === "default") return "";
  if (mode === "random") return RANDOM_MAP;
  return current.trim() === RANDOM_MAP ? "" : current;
}

export interface SettingsSummaryInput {
  lobbyType: LobbyType;
  factionMode: FactionMode;
  playerCount: number;
  vpsToWin: VpOption;
  undoPolicy: UndoPolicy;
  clock: ClockSettings;
  pax: boolean;
  paxShardCopies: number;
  /** `null` = the whole playable pool is in play. */
  factionPoolCount: number | null;
  drawTwo: boolean;
  mapString: string;
  speakerIndex: SpeakerIndex;
}

/** Label/value lines of the lobby's read-only settings summary (R44.5c). */
export function settingsSummaryLines(input: SettingsSummaryInput): { label: string; value: string }[] {
  const undo = UNDO_POLICIES.find((p) => p.value === input.undoPolicy)?.label ?? input.undoPolicy;
  const clock = resolveClock(input.clock);
  const mapMode = mapModeOf(input.mapString);
  return [
    { label: "Lobby type", value: input.lobbyType === "milty" ? "Milty" : "Random" },
    { label: "Players", value: String(input.playerCount) },
    { label: "Points", value: `${input.vpsToWin} VP` },
    {
      label: "Factions",
      // Milty has no faction mode (R44.5c): never label it random/choose.
      value:
        input.lobbyType === "milty"
          ? "Milty draft"
          : input.factionMode === "random"
            ? "Random factions"
            : "Players choose",
    },
    {
      label: "Expansions",
      value: input.pax ? `PAX 1.0 · Shard ×${input.paxShardCopies}` : "Official content",
    },
    ...(input.lobbyType === "random" && input.factionMode === "choose"
      ? [
          {
            label: "Faction pool",
            value:
              input.factionPoolCount === null ? "All factions" : `${input.factionPoolCount} factions`,
          },
          { label: "Draw two", value: input.drawTwo ? "On" : "Off" },
        ]
      : []),
    { label: "Undo", value: undo },
    {
      label: "Time limit",
      value: clock ? `${clock.total_minutes} min, +${clock.increment_seconds}s` : "Off",
    },
    ...(input.lobbyType === "random"
      ? [
          {
            label: "Map",
            value:
              mapMode === "random"
                ? "Random map"
                : mapMode === "custom"
                  ? "Custom map string"
                  : "Default map",
          },
          {
            label: "First speaker",
            value: input.speakerIndex === null ? "Random" : `Player ${input.speakerIndex + 1}`,
          },
        ]
      : []),
  ];
}
