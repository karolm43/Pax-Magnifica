/*
 * The lobby creator (R44.5c, T-0533): Play -> "Create lobby" lands here, before any
 * lobby exists, and every game setting lives here. "Open lobby" then opens the
 * lobby (seats only). The host reopens it from the lobby via "Game settings"
 * (`mode="edit"`): fixed fields (lobby type, player count, PAX/sources + Shard,
 * faction mode, pool, draw two) are disabled with the reason (R44.5c: PAX is
 * fixed once the lobby is open, T-0743 attempt 2), and only points, undo,
 * clock and — Random only — map and first speaker can change; guests never
 * open edit mode.
 *
 * This component edits a local copy and hands the whole value back on submit, so
 * Cancel changes nothing. With Milty chosen in create mode the submit button
 * reads "Generate draft" instead: `onPrepareMilty` first opens the new lobby
 * unlisted (reset) and PUTs the Milty draft (T-0599), then the stateless
 * preview (`onGenerateMilty`) shows slices/factions to the host only;
 * accepting it (`onAcceptMilty`) accepts the proposal and lists the lobby.
 */
import { useId, useRef, useState, type ReactNode } from "react";
import { Switch, buttonClass, MoreBelowAnchor } from "@/ds";
import { PageFrame } from "@/ds/PageFrame";
import { CountStepper } from "@/ds/forms";
import { IconSettings } from "@tabler/icons-react";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { PaxDlcTile } from "@/shared/ui/PaxDlcTile";
import { useSettingsStore } from "@/state/appStore";
import type { FactionInfo } from "@/api/useNewGame";
import {
  MAX_PLAYERS,
  MIN_PLAYERS,
  useSetupStore,
  validateMapString,
  type FactionMode,
  type LobbyType,
} from "../useSetupStore";
import { FactionPoolModal } from "../room/FactionPoolModal";
import {
  TIME_PRESETS,
  UNDO_POLICIES,
  VP_OPTIONS,
  clampClockIncrement,
  clampClockMinutes,
  resolveClock,
} from "../room/lobbySettings";
import {
  FIXED_REASON,
  clampSpeakerIndex,
  mapModeOf,
  normalizeCreatorValue,
  mapStringForMode,
  playerCountForLobbyType,
  type CreatorValue,
  type MapMode,
} from "./creatorModel";
import {
  MIN_MILTY_FACTIONS,
  MIN_MILTY_SLICES,
  normalizeMiltySettings,
  type MiltyGenerateRequest,
  type MiltyProposal,
  type MiltySettings,
} from "./miltySettings";
import { MiltyPreview } from "./MiltyPreview";
import { SliceSettingsModal } from "./SliceSettingsModal";
import styles from "./LobbyCreator.module.css";

const PLAYER_COUNTS = Array.from(
  { length: MAX_PLAYERS - MIN_PLAYERS + 1 },
  (_, i) => MIN_PLAYERS + i,
);

function SegmentedGroup({
  label,
  valueKey,
  hint,
  big = false,
  children,
}: {
  label: string;
  valueKey: string;
  /** One of the decisions that shape the game: large plates. */
  big?: boolean;
  /** Rendered inside the group, under its segment (T-0537 attempt 2: a hint
   *  as a grid sibling detached from its control in the Game panel). */
  hint?: ReactNode;
  children: ReactNode;
}) {
  const hintId = useId();
  return (
    <section className={styles.section}>
      <h2 className={styles.sectionTitle}>{label}</h2>
      <div
        className={`${styles.segment} ${big ? styles.segmentBig : ""}`}
        role="radiogroup"
        aria-label={valueKey}
        aria-describedby={hint ? hintId : undefined}
      >
        {children}
      </div>
      {hint && <div id={hintId}>{hint}</div>}
    </section>
  );
}

function Segment({
  selected,
  label,
  onPick,
}: {
  selected: boolean;
  label: string;
  onPick: () => void;
}) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      aria-label={label}
      className={`${styles.segmentItem} ${selected ? styles.segmentItemOn : ""}`}
      onClick={onPick}
    >
      {label}
    </button>
  );
}

function Option({
  selected,
  title,
  text,
  onPick,
}: {
  selected: boolean;
  title: string;
  text: string;
  onPick: () => void;
}) {
  const textId = useId();
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      aria-label={title}
      aria-describedby={textId}
      className={`${styles.option} ${selected ? styles.optionOn : ""}`}
      onClick={onPick}
    >
      <span className={styles.optionTitle}>{title}</span>
      <span id={textId} className={styles.optionText}>{text}</span>
    </button>
  );
}

/** A field group frozen after opening: disabled controls + the visible reason. */
function FixedGroup({
  disabled,
  reason = FIXED_REASON,
  children,
}: {
  disabled: boolean;
  reason?: string;
  children: ReactNode;
}) {
  return (
    <>
      <fieldset disabled={disabled} className={styles.lockSet}>
        {children}
      </fieldset>
      {/* An empty reason suppresses the sibling hint (the group renders its
          own hint inside its section instead — Players, T-0537 attempt 2). */}
      {disabled && reason !== "" && <p className={styles.hint}>{reason}</p>}
    </>
  );
}

/**
 * One custom-clock field (T-0924): the typed text stays local while editing, the
 * value commits on Enter or blur, and an emptied field falls back to the last
 * committed value. Shared by Minutes and Increment.
 */
function ClockField({
  label,
  ariaLabel,
  min,
  max,
  clamp,
  value,
  onCommit,
}: {
  label: string;
  ariaLabel: string;
  min: number;
  max: number;
  clamp: (value: number) => number;
  value: number;
  onCommit: (value: number) => void;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const commit = () => {
    if (draft === null) return;
    const raw = draft.trim();
    setDraft(null);
    if (raw === "" || !Number.isFinite(Number(raw))) return;
    const next = clamp(Number(raw));
    if (next !== value) onCommit(next);
  };
  return (
    <label className={styles.field}>
      <span className={styles.fieldLabel}>{label}</span>
      <input
        className={styles.input}
        type="number"
        min={min}
        max={max}
        aria-label={ariaLabel}
        value={draft ?? String(value)}
        onChange={(e) => setDraft(e.currentTarget.value)}
        onBlur={commit}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            commit();
          }
        }}
      />
    </label>
  );
}

function valueFromStore(): CreatorValue {
  const s = useSetupStore.getState();
  return {
    lobbyName: "",
    listed: true,
    lobbyType: s.lobbyType,
    factionMode: s.factionMode,
    playerCount: s.playerCount,
    pax: s.pax,
    paxShardCopies: s.paxShardCopies,
    vpsToWin: s.vpsToWin,
    undoPolicy: s.undoPolicy,
    clock: { ...s.clock },
    factionPool: s.factionPool,
    drawTwo: s.drawTwo,
    mapString: s.mapString,
    speakerIndex: s.speakerIndex,
    miltySettings: normalizeMiltySettings(s.miltySettings),
  };
}

export function LobbyCreator({
  mode,
  factions,
  initial,
  onSubmit,
  onCancel,
  onGenerateMilty,
  onAcceptMilty,
  onPrepareMilty,
  onDiscardMiltyPreview,
  busy = false,
}: {
  mode: "create" | "edit";
  factions: readonly FactionInfo[];
  /** Overrides over the store's current values (e.g. browser's name/listed). */
  initial?: Partial<CreatorValue>;
  onSubmit: (value: CreatorValue) => void | Promise<void>;
  onCancel: () => void;
  /**
   * Milty create flow (T-0535): the stateless preview generate. Absent (edit
   * mode) the Milty block is fixed and submit saves settings as usual.
   */
  onGenerateMilty?: (request: MiltyGenerateRequest) => Promise<MiltyProposal>;
  /** Accepting the preview: open the lobby with these settings + proposal. */
  onAcceptMilty?: (
    value: CreatorValue,
    proposal: MiltyProposal,
  ) => Promise<void>;
  /**
   * Before the FIRST generate (T-0599): open the new lobby unlisted with a
   * reset and PUT the Milty draft, so a leftover draft from an earlier lobby
   * can never refuse the generate. The preview's rerolls do not re-prepare.
   */
  onPrepareMilty?: (value: CreatorValue) => Promise<void>;
  /**
   * "Back to the creator" from the preview (T-0599): discard the prepared
   * lobby (close it) so no half-open lobby is left behind.
   */
  onDiscardMiltyPreview?: () => Promise<void> | void;
  busy?: boolean;
}) {
  const fixed = mode === "edit";
  const [value, setValue] = useState<CreatorValue>(() =>
    normalizeCreatorValue({ ...valueFromStore(), ...initial }),
  );
  const [mapMode, setMapMode] = useState<MapMode>(() =>
    mapModeOf(value.mapString),
  );
  const [poolOpen, setPoolOpen] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [sliceSettingsOpen, setSliceSettingsOpen] = useState(false);
  /** Slice-count maximum reported by a generate (null until the first one). */
  const [maxSlices, setMaxSlices] = useState<number | null>(null);
  const [proposal, setProposal] = useState<MiltyProposal | null>(null);
  const [previewValue, setPreviewValue] = useState<CreatorValue | null>(null);
  const [previewKey, setPreviewKey] = useState(0);
  const [generating, setGenerating] = useState(false);
  const generateInFlight = useRef(false);

  const patch = (next: Partial<CreatorValue>) =>
    setValue((v) => ({ ...v, ...next }));

  const patchClock = (next: Partial<CreatorValue["clock"]>) =>
    setValue((v) => ({ ...v, clock: { ...v.clock, ...next } }));

  /** Largest faction count the current pool can supply (bans draw six more). */
  const factionCountMax = (pool: CreatorValue["factionPool"], bans: boolean) =>
    Math.max(
      MIN_MILTY_FACTIONS,
      (pool === null ? factions.length : pool.length) - (bans ? 6 : 0),
    );

  const normalizeWithLimits = (v: CreatorValue): CreatorValue =>
    normalizeCreatorValue(v, {
      maxFactions: factionCountMax(v.factionPool, v.miltySettings.bans),
      maxSlices,
    });

  const patchMilty = (next: Partial<MiltySettings>) =>
    setValue((v) =>
      normalizeWithLimits({
        ...v,
        miltySettings: { ...v.miltySettings, ...next },
      }),
    );

  const choosePlayerCount = (count: number) =>
    setValue((v) => ({
      ...v,
      playerCount: count,
      speakerIndex: clampSpeakerIndex(v.speakerIndex, count),
    }));

  const chooseLobbyType = (lobbyType: LobbyType) => {
    // Milty clears the map string below; the chosen plate must say the same on the way back.
    if (lobbyType === "milty") setMapMode("default");
    setValue((v) => {
      const playerCount = playerCountForLobbyType(lobbyType, v.playerCount);
      // Milty has no faction mode / map / speaker of its own (R44.5c): reset them
      // so a Random choice made a moment ago cannot leak into a Milty lobby.
      return normalizeCreatorValue({
        ...v,
        lobbyType,
        playerCount,
        speakerIndex: clampSpeakerIndex(v.speakerIndex, playerCount),
      });
    });
  };

  const chooseFactionMode = (factionMode: FactionMode) =>
    // Random factions are dealt at start — draw-two has nothing to deal (item 4).
    setValue((v) => normalizeCreatorValue({ ...v, factionMode }));

  const chooseMapMode = (modeNext: MapMode) => {
    setMapMode(modeNext);
    setValue((v) => ({
      ...v,
      mapString: mapStringForMode(modeNext, v.mapString),
    }));
  };

  const milty = value.lobbyType === "milty";
  const activeClock = resolveClock(value.clock);
  const mapError = validateMapString(value.mapString);
  const poolLabel =
    value.factionPool === null
      ? `All ${factions.length} factions · Choose`
      : `${value.factionPool.length} of ${factions.length} factions · Choose`;

  const generateDraft = async () => {
    if (!onGenerateMilty || generateInFlight.current) return;
    generateInFlight.current = true;
    setGenerating(true);
    setSubmitError(null);
    const current = normalizeWithLimits(value);
    try {
      // T-0599: open the new lobby (unlisted, reset) and store `miltySettings`
      // BEFORE the first generate, so a leftover earlier lobby's draft on the
      // server cannot refuse it. A prepare failure surfaces here and the
      // generate never runs.
      if (onPrepareMilty) await onPrepareMilty(current);
      const result = await onGenerateMilty({
        sliceCount: current.miltySettings.sliceCount,
        factionCount: current.miltySettings.factionCount,
        bans: current.miltySettings.bans,
        sliceSettings: current.miltySettings.sliceSettings,
        pax: current.pax,
        factionPool: current.factionPool,
        reroll: "all",
      });
      setMaxSlices(result.maxSliceCount);
      setPreviewValue(current);
      setProposal(result);
      setPreviewKey((k) => k + 1);
    } catch (e) {
      // The settings stay as edited; a later Generate re-prepares (reset)
      // before generating, so a prepared-but-failed lobby never blocks it.
      setSubmitError(
        e instanceof Error
          ? e.message
          : "No valid slices with these settings - loosen the limits.",
      );
    } finally {
      generateInFlight.current = false;
      setGenerating(false);
    }
  };

  const submit = async () => {
    if (milty && !fixed && onGenerateMilty && onAcceptMilty) {
      await generateDraft();
      return;
    }
    setSubmitError(null);
    try {
      await onSubmit(normalizeWithLimits(value));
    } catch (e) {
      setSubmitError(
        e instanceof Error ? e.message : "Could not save the settings.",
      );
    }
  };

  if (proposal && previewValue && onAcceptMilty) {
    return (
      <MiltyPreview
        key={previewKey}
        config={{
          sliceCount: previewValue.miltySettings.sliceCount,
          factionCount: previewValue.miltySettings.factionCount,
          bans: previewValue.miltySettings.bans,
          sliceSettings: previewValue.miltySettings.sliceSettings,
          pax: previewValue.pax,
          factionPool: previewValue.factionPool,
        }}
        initialProposal={proposal}
        factions={factions}
        pax={previewValue.pax}
        onGenerate={(request) => {
          if (!onGenerateMilty)
            return Promise.reject(new Error("Milty generate unavailable."));
          return onGenerateMilty(request);
        }}
        onAccept={async (next) => {
          await onAcceptMilty(normalizeWithLimits(previewValue), next);
        }}
        onBack={async () => {
          // T-0599: discard the prepared lobby first (awaited, so its close
          // cannot race a later prepare) — Back leaves no listed lobby behind.
          try {
            await onDiscardMiltyPreview?.();
          } finally {
            setProposal(null);
            setPreviewValue(null);
          }
        }}
      />
    );
  }

  // The clock detail renders inside the Time limit group (attempt 2: as a
  // grid sibling it detached from its preset chips in the Game panel).
  const clockHint =
    value.clock.preset === "custom" ? (
      <div className={styles.customClock}>
        <ClockField
          label="Minutes"
          ariaLabel="Custom time in minutes"
          min={1}
          max={1440}
          clamp={clampClockMinutes}
          value={value.clock.customMinutes}
          onCommit={(customMinutes) => patchClock({ customMinutes })}
        />
        <ClockField
          label="Increment (seconds)"
          ariaLabel="Custom increment in seconds"
          min={0}
          max={3600}
          clamp={clampClockIncrement}
          value={value.clock.customIncrementSeconds}
          onCommit={(customIncrementSeconds) =>
            patchClock({ customIncrementSeconds })
          }
        />
      </div>
    ) : activeClock ? (
      <p className={styles.hint}>
        {activeClock.total_minutes} minutes total, +
        {activeClock.increment_seconds}s after each move.
      </p>
    ) : (
      <p className={styles.hint}>No chess clock.</p>
    );

  const back = (
    <button
      type="button"
      className={fixed ? buttonClass("default", "md") : styles.back}
      onClick={onCancel}
      disabled={busy || generating}
    >
      Back
    </button>
  );
  const form = (
    <form
      className={styles.form}
      aria-label={fixed ? "Game settings" : "Create a lobby"}
      onSubmit={(e) => {
        e.preventDefault();
        void submit();
      }}
    >
      <div className={styles.scroll}>
        <div className={styles.root}>
          <div className={styles.mainColumn}>
            <section className={styles.section}>
              <h2 className={styles.sectionTitle}>Lobby type</h2>
              <FixedGroup disabled={fixed}>
                <div
                  className={styles.optionList}
                  role="radiogroup"
                  aria-label="Lobby type"
                >
                  <Option
                    selected={value.lobbyType === "random"}
                title="Random"
                    text="Players pick a faction on the board, or get one at random. You choose the map."
                    onPick={() => chooseLobbyType("random")}
                  />
                  <Option
                    selected={value.lobbyType === "milty"}
                title="Milty"
                    text="Six players draft a slice of the map, a faction and a position in turns."
                    onPick={() => chooseLobbyType("milty")}
                  />
                </div>
              </FixedGroup>
            </section>

            <div className={styles.pair}>
              <FixedGroup disabled={fixed || milty} reason="">
                <SegmentedGroup
                  label="Players"
                  valueKey="Number of players"
                  big
                  hint={
                    milty ? (
                      <p className={styles.hint}>Milty seats six players.</p>
                    ) : undefined
                  }
                >
                  {PLAYER_COUNTS.map((n) => (
                    <Segment
                      key={n}
                      label={String(n)}
                      selected={value.playerCount === n}
                      onPick={() => choosePlayerCount(n)}
                    />
                  ))}
                </SegmentedGroup>
              </FixedGroup>

              <SegmentedGroup label="Points" valueKey="Victory points" big>
                {VP_OPTIONS.map((v) => (
                  <Segment
                    key={v}
                    label={String(v)}
                    selected={value.vpsToWin === v}
                    onPick={() => patch({ vpsToWin: v })}
                  />
                ))}
              </SegmentedGroup>
            </div>

            {milty ? (
              <section
                className={styles.section}
                aria-label="Milty draft settings"
              >
                <h2 className={styles.sectionTitle}>Milty draft settings</h2>
                <FixedGroup disabled={fixed}>
                  <div className={styles.pair}>
                    <div className={styles.field}>
                      <span className={styles.fieldLabel}>Faction count</span>
                      <CountStepper
                        label="Faction count"
                        min={MIN_MILTY_FACTIONS}
                        max={factionCountMax(
                          value.factionPool,
                          value.miltySettings.bans,
                        )}
                        value={value.miltySettings.factionCount}
                        onChange={(factionCount) =>
                          patchMilty({ factionCount })
                        }
                      />
                    </div>
                    <div className={styles.field}>
                      <span className={styles.fieldLabel}>Slice count</span>
                      <CountStepper
                        label="Slice count"
                        min={MIN_MILTY_SLICES}
                        max={maxSlices ?? undefined}
                        value={value.miltySettings.sliceCount}
                        onChange={(sliceCount) => patchMilty({ sliceCount })}
                      />
                    </div>
                  </div>
                  <p className={styles.hint}>
                    Factions {MIN_MILTY_FACTIONS}..
                    {factionCountMax(
                      value.factionPool,
                      value.miltySettings.bans,
                    )}
                    {value.miltySettings.bans ? " (bans draw six more)" : ""}.
                    Slices from {MIN_MILTY_SLICES}
                    {maxSlices !== null
                      ? ` to ${maxSlices}`
                      : ", up to what the tile pool allows"}
                    .
                  </p>
                  <div className={styles.pair}>
                    <section className={styles.section}>
                      <Switch
                        aria-label="Faction bans"
                        label="Faction bans"
                        disabled={fixed}
                        checked={value.miltySettings.bans}
                        onChange={(e) =>
                          patchMilty({ bans: e.currentTarget.checked })
                        }
                      />
                      <p className={styles.hint}>
                        Each seat bans one faction before the snake draft.
                      </p>
                      <button
                        type="button"
                        className={buttonClass("default", "md")}
                        onClick={() => setSliceSettingsOpen(true)}
                      >
                        <IconSettings size={17} aria-hidden />
                        Milty slice settings
                      </button>
                    </section>
                    <section className={styles.section}>
                      <h3 className={styles.fieldLabel}>Faction pool</h3>
                      <button
                        type="button"
                        className={buttonClass("default", "md")}
                        onClick={() => setPoolOpen(true)}
                      >
                        {poolLabel}
                      </button>
                      <p className={styles.hint}>
                        Limits the Milty faction draw.
                      </p>
                    </section>
                  </div>
                </FixedGroup>
              </section>
            ) : (
              <section className={styles.section}>
                <h2 className={styles.sectionTitle}>Map</h2>
                <div
                  className={styles.optionList}
                  role="radiogroup"
                  aria-label="Map source"
                >
                  <Option
                    selected={mapMode === "default"}
                    title="Default map"
                    text="The built-in 6-player test layout."
                    onPick={() => chooseMapMode("default")}
                  />
                  <Option
                    selected={mapMode === "random"}
                    title="Random map"
                    text="Random systems on every ring, new layout each game."
                    onPick={() => chooseMapMode("random")}
                  />
                  <Option
                    selected={mapMode === "custom"}
                    title="Custom map string"
                    text="Paste an AsyncTI4 map string (tile numbers)."
                    onPick={() => chooseMapMode("custom")}
                  />
                </div>
                {mapMode === "custom" && (
                  <textarea
                    className={`${styles.input} ${styles.textarea}`}
                    aria-label="Map string"
                    placeholder="e.g. 23 49 77 66 71 39 …"
                    rows={4}
                    spellCheck={false}
                    value={value.mapString}
                    onChange={(e) =>
                      patch({ mapString: e.currentTarget.value })
                    }
                  />
                )}
                {mapMode === "custom" && mapError && (
                  <p className={styles.error} role="alert">
                    {mapError}
                  </p>
                )}
              </section>
            )}

            <div className={styles.pair}>
              <SegmentedGroup label="Undo" valueKey="Undo policy">
                {UNDO_POLICIES.map((policy) => (
                  <Segment
                    key={policy.value}
                    label={policy.label}
                    selected={value.undoPolicy === policy.value}
                    onPick={() => patch({ undoPolicy: policy.value })}
                  />
                ))}
              </SegmentedGroup>

              <SegmentedGroup
                label="Time limit"
                valueKey="Time limit"
                hint={clockHint}
              >
                {TIME_PRESETS.map((preset) => (
                  <Segment
                    key={preset.id}
                    label={preset.label}
                    selected={value.clock.preset === preset.id}
                    onPick={() =>
                      patch({ clock: { ...value.clock, preset: preset.id } })
                    }
                  />
                ))}
              </SegmentedGroup>
            </div>
          </div>

          <div className={styles.sideColumn}>
            <section className={styles.section}>
              <h2 className={styles.sectionTitle}>Lobby</h2>
              <label className={styles.field}>
                <span className={styles.fieldLabel}>Lobby name</span>
                <input
                  className={styles.input}
                  type="text"
                  aria-label="Lobby name"
                  value={value.lobbyName}
                  maxLength={60}
                  placeholder="Friday night game"
                  onChange={(e) => patch({ lobbyName: e.currentTarget.value })}
                />
              </label>
              <div
                className={styles.segment}
                role="radiogroup"
                aria-label="Who can find it"
              >
                {[
                  {
                    value: true,
                    label: "Listed",
                    text: "Friends see it in their list",
                  },
                  {
                    value: false,
                    label: "Invite only",
                    text: "Only with your link",
                  },
                ].map((option) => (
                  <button
                    key={option.label}
                    type="button"
                    role="radio"
                    aria-checked={value.listed === option.value}
                    aria-label={option.label}
                    className={`${styles.segmentItem} ${value.listed === option.value ? styles.segmentItemOn : ""}`}
                    onClick={() => patch({ listed: option.value })}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
            </section>

            {!milty && (
              <section className={styles.section}>
                <h2 className={styles.sectionTitle}>Factions</h2>
                <FixedGroup disabled={fixed}>
                  <div
                    className={styles.segment}
                    role="radiogroup"
                    aria-label="Faction mode"
                  >
                    <Segment
                      label="Players choose"
                      selected={value.factionMode === "choose"}
                      onPick={() => chooseFactionMode("choose")}
                    />
                    <Segment
                      label="Random factions"
                      selected={value.factionMode === "random"}
                      onPick={() => chooseFactionMode("random")}
                    />
                  </div>
                  {value.factionMode === "choose" && (
                    <div className={styles.pair}>
                      <section className={styles.section}>
                        <h3 className={styles.fieldLabel}>Faction pool</h3>
                        <button
                          type="button"
                          className={buttonClass("default", "md")}
                          onClick={() => setPoolOpen(true)}
                        >
                          {poolLabel}
                        </button>
                        <p className={styles.hint}>
                          Limits the Random draw and the draw-two deal.
                        </p>
                      </section>
                      <section className={styles.section}>
                        <h3 className={styles.fieldLabel}>Draw two</h3>
                        <div
                          className={styles.segment}
                          role="radiogroup"
                          aria-label="Draw two"
                        >
                          <Segment
                            label="Off"
                            selected={!value.drawTwo}
                            onPick={() => patch({ drawTwo: false })}
                          />
                          <Segment
                            label="On"
                            selected={value.drawTwo}
                            onPick={() => patch({ drawTwo: true })}
                          />
                        </div>
                        <p className={styles.hint}>
                          Every seat gets two factions and keeps one.
                        </p>
                      </section>
                    </div>
                  )}
                </FixedGroup>
              </section>
            )}

            {/* The creator toggle writes the host's remembered `settings.paxDefault`
            (T-0743). Once the lobby is open, R44.5c fixes PAX and the Shard count
            for everyone, the host included; guests only see the read-only summary. */}
            <FixedGroup disabled={fixed} reason="Fixed once the lobby is open.">
              <section className={styles.section}>
                <h2 className={styles.sectionTitle}>Expansions (DLC)</h2>
                <PaxDlcTile
                  enabled={value.pax}
                  onChange={(pax) => {
                    // A different content set has a different tile pool: the
                    // reported slice maximum no longer applies (T-0535 attempt 2).
                    setMaxSlices(null);
                    patch({ pax });
                    useSettingsStore
                      .getState()
                      .updateSettings({ paxDefault: pax });
                  }}
                  disabled={fixed}
                  description={`${PAX_VERSION_LABEL} fan cards and a PAX relic deck for this game.`}
                />
                {value.pax && (
                  <div className={styles.dlcShards}>
                    <span className={styles.fieldLabel}>
                      Shard of the Throne copies
                    </span>
                    <div
                      className={styles.segment}
                      role="radiogroup"
                      aria-label="Shard of the Throne copies"
                    >
                      {[1, 2, 3].map((n) => (
                        <Segment
                          key={n}
                          label={String(n)}
                          selected={value.paxShardCopies === n}
                          onPick={() => patch({ paxShardCopies: n })}
                        />
                      ))}
                    </div>
                  </div>
                )}
              </section>
            </FixedGroup>

            {!milty && (
              <SegmentedGroup
                label="Speaker"
                valueKey="First speaker"
                hint={
                  <p className={styles.hint}>
                    {value.speakerIndex === null
                      ? "The first speaker is drawn at random."
                      : `Player ${value.speakerIndex + 1} speaks first.`}
                  </p>
                }
              >
                <Segment
                  label="Random"
                  selected={value.speakerIndex === null}
                  onPick={() => patch({ speakerIndex: null })}
                />
                {Array.from({ length: value.playerCount }, (_, i) => i).map(
                  (i) => (
                    <Segment
                      key={i}
                      label={`Player ${i + 1}`}
                      selected={value.speakerIndex === i}
                      onPick={() => patch({ speakerIndex: i })}
                    />
                  ),
                )}
              </SegmentedGroup>
            )}
          </div>
        </div>
        <MoreBelowAnchor className={styles.cue} />
      </div>
      {submitError && (
        <p className={styles.error} role="alert">
          {submitError}
        </p>
      )}

      <div className={styles.actions}>
        {fixed && back}
        <button
          type="submit"
          className={buttonClass("primary", "lg")}
          disabled={busy || generating}
        >
          {busy
            ? "Opening…"
            : generating
              ? "Generating…"
              : fixed
                ? "Save settings"
                : milty && onGenerateMilty && onAcceptMilty
                  ? "Generate draft"
                  : "Open lobby"}
        </button>
      </div>

      <FactionPoolModal
        opened={poolOpen}
        factions={factions}
        pool={value.factionPool}
        onClose={() => setPoolOpen(false)}
        onApply={(pool) =>
          setValue((v) => normalizeWithLimits({ ...v, factionPool: pool }))
        }
      />

      <SliceSettingsModal
        opened={sliceSettingsOpen}
        value={value.miltySettings.sliceSettings}
        sliceCount={value.miltySettings.sliceCount}
        maxSliceCount={maxSlices}
        onClose={() => setSliceSettingsOpen(false)}
        onSave={(sliceSettings) => {
          // Toggling tiers changes the pool arithmetic: forget the old maximum.
          if (
            sliceSettings.useTiers !==
            value.miltySettings.sliceSettings.useTiers
          ) {
            setMaxSlices(null);
          }
          patchMilty({ sliceSettings });
        }}
      />
    </form>
  );
  return fixed ? (
    form
  ) : (
    <PageFrame scene title="Create lobby" className={styles.frame} back={back}>
      {form}
    </PageFrame>
  );
}
