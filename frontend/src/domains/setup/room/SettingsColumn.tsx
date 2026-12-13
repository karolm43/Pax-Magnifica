/*
 * Left column of the lobby room (T-0474): the host's settings as segmented
 * chip groups — players, victory points, first speaker, undo, time limit
 * (with Custom fields), faction pool, draw two, PAX + shard copies and the
 * map choice with a preview. A guest sees every group read-only (the whole
 * column sits in a disabled fieldset); only their own seat row is editable.
 *
 * Player-count changes go through `room.setPlayerCount`; the first-speaker
 * clamp for a shrunken table lives in `useLobbyRoom` (single place).
 */
import { useState } from "react";
import { PaxDlcTile } from "@/shared/ui/PaxDlcTile";
import { useSetupStore, MAX_PLAYERS, MIN_PLAYERS, RANDOM_MAP } from "../useSetupStore";
import { useMapSeatInfo } from "../useMapSeatInfo";
import { SeatBoard } from "./SeatBoard";
import { FactionPoolModal } from "./FactionPoolModal";
import { VP_OPTIONS, UNDO_POLICIES, TIME_PRESETS, resolveClock } from "./lobbySettings";
import type { UseLobbyRoomResult } from "./useLobbyRoom";
import type { FactionInfo } from "@/api/useNewGame";
import styles from "./SettingsColumn.module.css";

const PLAYER_COUNTS = Array.from({ length: MAX_PLAYERS - MIN_PLAYERS + 1 }, (_, i) => MIN_PLAYERS + i);

function SegmentedGroup({
  label,
  valueKey,
  children,
}: {
  label: string;
  valueKey: string;
  children: React.ReactNode;
}) {
  return (
    <section className={styles.section}>
      <h2 className={styles.sectionTitle}>{label}</h2>
      <div className={styles.segment} role="radiogroup" aria-label={valueKey}>
        {children}
      </div>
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

export function SettingsColumn({
  room,
  factions,
  factionById,
  roleActive,
  isGuest,
  rolePax,
  links,
  listed,
  openSeats,
}: {
  room: UseLobbyRoomResult;
  factions: readonly FactionInfo[];
  factionById: ReadonlyMap<string, FactionInfo>;
  roleActive: boolean;
  isGuest: boolean;
  /** Host's PAX choice from the draft (guests read it from the role). */
  rolePax: boolean;
  links: readonly string[];
  listed: boolean;
  openSeats: number;
}) {
  const settings = room.settings;
  const canEdit = room.canEditSettings;
  const playerCount = useSetupStore((s) => s.playerCount);
  const mapString = useSetupStore((s) => s.mapString);
  const setMapString = useSetupStore((s) => s.setMapString);
  const pax = useSetupStore((s) => s.pax);
  const setPax = useSetupStore((s) => s.setPax);
  const paxShardCopies = useSetupStore((s) => s.paxShardCopies);
  const setPaxShardCopies = useSetupStore((s) => s.setPaxShardCopies);
  const applyControlPreset = useSetupStore((s) => s.applyControlPreset);
  const applyPreferredColors = useSetupStore((s) => s.applyPreferredColors);
  const shuffleColors = useSetupStore((s) => s.shuffleColors);

  const { seatFactions, unknownTiles } = useMapSeatInfo();
  const [poolOpen, setPoolOpen] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);
  const [mapMode, setMapMode] = useState<"default" | "random" | "custom">(
    mapString.trim() === RANDOM_MAP ? "random" : mapString.trim() ? "custom" : "default",
  );

  const factionName = (id: string) => factionById.get(id)?.name ?? id;
  const clock = settings.clock;
  const activeClock = resolveClock(clock);
  const paxShown = isGuest && roleActive ? rolePax : pax;

  // The speaker clamp lives in `useLobbyRoom` (single place): shrinking the
  // seats resets a fixed speaker outside them there.
  const changePlayerCount = (count: number) => room.setPlayerCount(count);

  const chooseMapMode = (mode: "default" | "random" | "custom") => {
    setMapMode(mode);
    if (mode === "default") setMapString("");
    if (mode === "random") setMapString(RANDOM_MAP);
    if (mode === "custom" && mapString.trim() === RANDOM_MAP) setMapString("");
  };

  const copy = async (link: string) => {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(link);
    } catch {
      window.prompt("Copy this link:", link);
    }
  };

  const poolLabel =
    settings.factionPool === null
      ? `All ${factions.length} factions · Choose`
      : `${settings.factionPool.length} of ${factions.length} factions · Choose`;

  return (
    <div className={styles.column}>
      {/* Invites matter only while a seat is open; a solo game never shows them. */}
      {roleActive && !isGuest && openSeats > 0 && (
        <section className={styles.section} aria-label="Invite friends">
          <h2 className={styles.sectionTitle}>Invite friends</h2>
          <p className={styles.hint}>
            {listed
              ? "Friends in your network see this lobby under Play. You can also send a link:"
              : "This lobby is not listed. Send your friends a link:"}
          </p>
          {links.length === 0 ? (
            <p className={styles.error}>No network address found - is ZeroTier connected?</p>
          ) : (
            links.map((link) => (
              <div key={link} className={styles.inviteRow}>
                <code className={styles.inviteLink}>{link}</code>
                <button
                  type="button"
                  className={styles.action}
                  aria-label={`Copy ${link}`}
                  onClick={() => void copy(link)}
                >
                  {copied === link ? "Copied" : "Copy"}
                </button>
              </div>
            ))
          )}
        </section>
      )}

      <fieldset disabled={!canEdit} className={styles.lockSet}>
        <SegmentedGroup label="Players" valueKey="Number of players">
          {PLAYER_COUNTS.map((n) => (
            <Segment
              key={n}
              label={String(n)}
              selected={playerCount === n}
              onPick={() => changePlayerCount(n)}
            />
          ))}
        </SegmentedGroup>

        <SegmentedGroup label="Points" valueKey="Victory points">
          {VP_OPTIONS.map((v) => (
            <Segment
              key={v}
              label={String(v)}
              selected={settings.vpsToWin === v}
              onPick={() => room.setVpsToWin(v)}
            />
          ))}
        </SegmentedGroup>

        <SegmentedGroup label="Speaker" valueKey="First speaker">
          <Segment
            label="Random"
            selected={settings.speakerIndex === null}
            onPick={() => room.setSpeakerIndex(null)}
          />
          {room.seats.map((seat) => (
            <Segment
              key={seat.index}
              label={`Player ${seat.index + 1}`}
              selected={settings.speakerIndex === seat.index}
              onPick={() => room.setSpeakerIndex(seat.index)}
            />
          ))}
        </SegmentedGroup>
        <p className={styles.hint}>
          {settings.speakerIndex === null
            ? "The first speaker is drawn at random."
            : `Player ${settings.speakerIndex + 1} (${room.seats[settings.speakerIndex]?.displayName ?? "seat"}) speaks first.`}
        </p>

        <SegmentedGroup label="Undo" valueKey="Undo policy">
          {UNDO_POLICIES.map((policy) => (
            <Segment
              key={policy.value}
              label={policy.label}
              selected={settings.undoPolicy === policy.value}
              onPick={() => room.setUndoPolicy(policy.value)}
            />
          ))}
        </SegmentedGroup>

        <SegmentedGroup label="Time limit" valueKey="Time limit">
          {TIME_PRESETS.map((preset) => (
            <Segment
              key={preset.id}
              label={preset.label}
              selected={clock.preset === preset.id}
              onPick={() => room.setClock({ preset: preset.id })}
            />
          ))}
        </SegmentedGroup>
        {clock.preset === "custom" ? (
          <div className={styles.customClock}>
            <label className={styles.field}>
              <span className={styles.fieldLabel}>Minutes</span>
              <input
                className={styles.input}
                type="number"
                min={1}
                max={1440}
                aria-label="Custom time in minutes"
                value={clock.customMinutes}
                onChange={(e) =>
                  room.setClock({ customMinutes: Number(e.currentTarget.value) })
                }
              />
            </label>
            <label className={styles.field}>
              <span className={styles.fieldLabel}>Increment (seconds)</span>
              <input
                className={styles.input}
                type="number"
                min={0}
                max={3600}
                aria-label="Custom increment in seconds"
                value={clock.customIncrementSeconds}
                onChange={(e) =>
                  room.setClock({ customIncrementSeconds: Number(e.currentTarget.value) })
                }
              />
            </label>
          </div>
        ) : activeClock ? (
          <p className={styles.hint}>
            {activeClock.total_minutes} minutes total, +{activeClock.increment_seconds}s after
            each move.
          </p>
        ) : (
          <p className={styles.hint}>No chess clock.</p>
        )}

        <section className={styles.section}>
          <h2 className={styles.sectionTitle}>Faction pool</h2>
          <button type="button" className={styles.poolButton} onClick={() => setPoolOpen(true)}>
            {poolLabel}
          </button>
          <p className={styles.hint}>Limits the Random draw and the draw-two deal.</p>
        </section>

        <SegmentedGroup label="Draw two" valueKey="Draw two">
          <Segment label="Off" selected={!settings.drawTwo} onPick={() => room.setDrawTwo(false)} />
          <Segment label="On" selected={settings.drawTwo} onPick={() => room.setDrawTwo(true)} />
        </SegmentedGroup>
        {settings.drawTwo && (
          <div className={styles.dealBox}>
            <p className={styles.hint}>
              Each seat is dealt two factions and picks one. Bots take their first offer.
            </p>
            <button
              type="button"
              className={styles.action}
              disabled={room.dealing}
              onClick={() => void room.deal()}
            >
              {room.dealing ? "Dealing…" : "Deal factions"}
            </button>
            {room.dealError && (
              <p className={styles.error} role="alert">
                {room.dealError}
              </p>
            )}
          </div>
        )}

        <section className={styles.section}>
          <h2 className={styles.sectionTitle}>Expansions (DLC)</h2>
          <PaxDlcTile
            enabled={paxShown}
            onChange={setPax}
            disabled={isGuest}
            description="PAX 1.0 fan cards and a PAX relic deck for this game."
          />
          {paxShown && (
            <div className={styles.dlcShards}>
              <span className={styles.fieldLabel}>Shard of the Throne copies</span>
              <div className={styles.segment} role="radiogroup" aria-label="Shard of the Throne copies">
                {[1, 2, 3].map((n) => (
                  <Segment
                    key={n}
                    label={String(n)}
                    selected={paxShardCopies === n}
                    onPick={() => setPaxShardCopies(n)}
                  />
                ))}
              </div>
            </div>
          )}
        </section>

        <section className={styles.section}>
          <h2 className={styles.sectionTitle}>Map</h2>
          <div className={styles.optionList} role="radiogroup" aria-label="Map source">
            <button
              type="button"
              role="radio"
              aria-checked={mapMode === "default"}
              className={`${styles.option} ${mapMode === "default" ? styles.optionOn : ""}`}
              onClick={() => chooseMapMode("default")}
            >
              <span className={styles.optionTitle}>Default map</span>
              <span className={styles.optionText}>The built-in 6-player test layout.</span>
            </button>
            <button
              type="button"
              role="radio"
              aria-checked={mapMode === "random"}
              className={`${styles.option} ${mapMode === "random" ? styles.optionOn : ""}`}
              onClick={() => chooseMapMode("random")}
            >
              <span className={styles.optionTitle}>Random map</span>
              <span className={styles.optionText}>Random systems on every ring, new layout each game.</span>
            </button>
            <button
              type="button"
              role="radio"
              aria-checked={mapMode === "custom"}
              className={`${styles.option} ${mapMode === "custom" ? styles.optionOn : ""}`}
              onClick={() => chooseMapMode("custom")}
            >
              <span className={styles.optionTitle}>Custom map string</span>
              <span className={styles.optionText}>Paste an AsyncTI4 map string (tile numbers).</span>
            </button>
          </div>
          {mapMode === "custom" && (
            <textarea
              className={`${styles.input} ${styles.textarea}`}
              aria-label="Map string"
              placeholder="e.g. 23 49 77 66 71 39 …"
              rows={4}
              spellCheck={false}
              value={mapString}
              onChange={(e) => setMapString(e.currentTarget.value)}
            />
          )}
          {mapMode === "custom" && unknownTiles.length > 0 && (
            <p className={styles.error}>
              Unknown tiles (not in the enabled sources): {unknownTiles.join(", ")}
            </p>
          )}
          {mapMode === "custom" && seatFactions && (
            <p className={styles.hint}>
              This map has home systems: each player gets the faction of their seat by default
              (changeable in the faction picker).
            </p>
          )}
          <div className={styles.mapPreview}>
            <SeatBoard
              slots={room.seats.map((s) => s.slot)}
              activeIndex={room.mySlot ?? 0}
              onPickSeat={(seat) => room.pickSeatPosition(room.mySlot ?? 0, seat)}
              seatFactions={seatFactions}
              factionName={factionName}
            />
          </div>
          <p className={styles.hint}>
            Map preview — click a seat to move your home position there.
          </p>
        </section>

        <section className={styles.section}>
          <h2 className={styles.sectionTitle}>Quick setup</h2>
          <div className={styles.actionList}>
            <button type="button" className={styles.action} onClick={() => applyControlPreset("HUMAN")}>
              All humans
            </button>
            <button type="button" className={styles.action} onClick={() => applyControlPreset("BOT")}>
              Me vs. bots
            </button>
            <button
              type="button"
              className={styles.action}
              onClick={() => applyPreferredColors(new Map(factionById))}
            >
              Preferred colours
            </button>
            <button type="button" className={styles.action} onClick={() => shuffleColors()}>
              Shuffle colours
            </button>
            <button type="button" className={styles.action} onClick={() => room.rollRandomFactions()}>
              Random factions
            </button>
          </div>
          <p className={styles.hint}>
            Picking a taken colour in a seat row swaps the two seats. “Random factions” rolls a
            faction for every seat still on Random.
          </p>
        </section>
      </fieldset>

      <FactionPoolModal
        opened={poolOpen}
        factions={factions}
        pool={settings.factionPool}
        onClose={() => setPoolOpen(false)}
        onApply={room.setFactionPool}
      />
    </div>
  );
}
