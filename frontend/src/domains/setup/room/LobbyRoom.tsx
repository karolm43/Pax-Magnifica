/*
 * One-screen lobby room (T-0474): after creating or joining a lobby the
 * players land here — top bar (name, host, visibility, invite copy, leave),
 * the host's settings column, "players around the table" with the big Start
 * button and its blockers under it, and the lobby chat column. Under
 * 1100 px the columns collapse to Settings / Table / Chat tabs.
 *
 * All state comes from the T-0473 hooks (`useLobbyRoom`, `useLobbyChat`) and
 * the setup store; this file only lays the screen out and forwards picks.
 * Guests see the host's settings read-only and edit only their own seat;
 * spectators are not in the room — they watch the running game instead.
 */
import { useMemo, useState } from "react";
import { PaxBadge } from "@/shared/ui/PaxBadge";
import { useLobby, useLobbyActions } from "@/domains/network/useLobby";
import { useLobbyRole } from "@/domains/network/setupSync";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useEngineConfig, type FactionInfo } from "@/api/useNewGame";
import { LobbyChatPanel } from "@/domains/chat/ChatPanel";
import { SetupToolbar } from "../SetupToolbar";
import { useMapSeatInfo } from "../useMapSeatInfo";
import { useSetupStore } from "../useSetupStore";
import { useLobbyRoom } from "./useLobbyRoom";
import { useLobbyChat } from "./useLobbyChat";
import { SettingsColumn } from "./SettingsColumn";
import { SeatRow } from "./SeatRow";
import { FactionPickerModal } from "./FactionPickerModal";
import styles from "./LobbyRoom.module.css";

type RoomTab = "settings" | "table" | "chat";

export function LobbyRoom({
  factions,
  factionById,
  seatPositions,
  networkLobby = false,
  onExit,
  onSettings,
  onStarted,
}: {
  factions: readonly FactionInfo[];
  factionById: ReadonlyMap<string, FactionInfo>;
  seatPositions?: readonly string[];
  /** The default submit path seats the lobby players (network lobby open). */
  networkLobby?: boolean;
  onExit?: () => void;
  onSettings?: () => void;
  /** After a successful start: the wizard shows the intro, then the game. */
  onStarted?: () => void | Promise<void>;
}) {
  const room = useLobbyRoom({ factions, seatPositions, networkLobby });
  const role = useLobbyRole();
  const { data: lobbyView } = useLobby(true);
  const { data: me } = useNetworkMe();
  const spectator = me?.spectator === true;
  const chat = useLobbyChat({
    chatSeq: lobbyView?.chat_seq,
    enabled: role.active && !spectator,
  });
  const { data: engineConfig } = useEngineConfig();
  const { seatFactions, unknownTiles } = useMapSeatInfo();
  const storePax = useSetupStore((s) => s.pax);
  const lobbyActions = useLobbyActions();

  const [tab, setTab] = useState<RoomTab>("table");
  const [pickerSeat, setPickerSeat] = useState<number | null>(null);
  const [copied, setCopied] = useState(false);
  const [nameDraft, setNameDraft] = useState<string | null>(null);

  const isGuest = room.isGuest;
  const canRename = role.active && !isGuest;
  const paxShown = isGuest && role.active ? role.pax : storePax;

  // The speaker clamp lives in `useLobbyRoom` (single place, host side; a
  // guest receives the correction through the draft).

  const blockers = useMemo(() => {
    const list = [...room.startBlockers];
    if (factions.length === 0) list.push("Loading factions…");
    if (unknownTiles.length > 0) {
      list.push(`Map string has unknown tiles: ${unknownTiles.join(", ")}`);
    }
    return list;
  }, [room.startBlockers, factions.length, unknownTiles]);

  const openSeats = useMemo(
    () =>
      room.seats.filter((s) => s.controlType === "HUMAN" && s.owner === null).length,
    [room.seats],
  );

  const botOptions = {
    difficulties: engineConfig?.valid_difficulties ?? [],
    personalities: engineConfig?.valid_personalities ?? [],
  };

  const commitName = async () => {
    const next = (nameDraft ?? "").trim();
    setNameDraft(null);
    if (!canRename || !next || next === role.lobbyName) return;
    try {
      await lobbyActions.open({ name: next });
    } catch {
      // the lobby poll keeps showing the server's name
    }
  };

  const setListed = async (listed: boolean) => {
    if (!canRename || listed === role.listed) return;
    try {
      await lobbyActions.open({ listed });
    } catch {
      // the lobby poll keeps showing the server's value
    }
  };

  const copyInvite = async () => {
    const link = role.links[0];
    if (!link) return;
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
    } catch {
      window.prompt("Copy this link:", link);
    }
  };

  const startGame = async () => {
    if (await room.start()) await onStarted?.();
  };

  const pickerSeatData =
    pickerSeat !== null ? (room.seats[pickerSeat] ?? null) : null;
  const factionName = (id: string) => factionById.get(id)?.name ?? id;

  if (spectator) {
    return (
      <div className={styles.stage}>
        <main className={styles.spectatorNote} aria-label="Spectating">
          <h1 className={styles.spectatorTitle}>You are watching this game</h1>
          <p className={styles.spectatorText}>
            Spectators do not sit in the lobby room. The game runs without a seat for you.
          </p>
        </main>
      </div>
    );
  }

  const startDisabled = isGuest || blockers.length > 0 || room.submitting;
  const statusText = isGuest
    ? "Waiting for the host to start the game."
    : blockers.length > 0
      ? blockers.join(" ")
      : "Everyone is ready — the host can start the game.";

  return (
    <div className={styles.stage}>
      {/* ── Top bar ─────────────────────────────────────────────────── */}
      <header className={styles.topBar}>
        <button type="button" className={styles.backButton} onClick={onExit}>
          {!role.active ? "← Back" : isGuest ? "← Leave lobby" : "← Close lobby"}
        </button>

        <div className={styles.titleBlock}>
          {canRename ? (
            <input
              className={styles.nameInput}
              aria-label="Lobby name"
              value={nameDraft ?? role.lobbyName}
              maxLength={60}
              onChange={(e) => setNameDraft(e.currentTarget.value)}
              onBlur={() => void commitName()}
              onKeyDown={(e) => {
                if (e.key === "Enter") void commitName();
              }}
            />
          ) : (
            <h1 className={styles.title}>{role.active && role.lobbyName ? role.lobbyName : "New game"}</h1>
          )}
          <span className={styles.subtitle}>
            {role.active && role.hostName ? `Hosted by ${role.hostName} · ` : ""}
            {role.active
              ? `${room.seats.filter((s) => s.owner !== null || s.isBot).length}/${room.seats.length} seated`
              : `${room.seats.length} players · local game`}
          </span>
        </div>

        <PaxBadge pax={role.active && isGuest ? role.pax : paxShown} />

        <div className={styles.visibility} role="radiogroup" aria-label="Lobby visibility">
          <button
            type="button"
            role="radio"
            aria-checked={role.listed}
            aria-label="Listed"
            className={`${styles.visibilityItem} ${role.listed ? styles.visibilityOn : ""}`}
            disabled={!canRename}
            onClick={() => void setListed(true)}
          >
            Listed
          </button>
          <button
            type="button"
            role="radio"
            aria-checked={!role.listed}
            aria-label="Invite only"
            className={`${styles.visibilityItem} ${!role.listed ? styles.visibilityOn : ""}`}
            disabled={!canRename}
            onClick={() => void setListed(false)}
          >
            Invite only
          </button>
        </div>

        <button
          type="button"
          className={styles.topAction}
          disabled={role.links.length === 0}
          onClick={() => void copyInvite()}
        >
          {copied ? "Invite link copied" : "Copy invite link"}
        </button>

        <SetupToolbar onSettings={onSettings} />
      </header>

      {/* ── Tabs (only rendered visibly under 1100 px) ───────────────── */}
      <nav className={styles.tabs} aria-label="Lobby room sections">
        {(
          [
            ["settings", "Settings"],
            ["table", "Table"],
            ["chat", "Chat"],
          ] as [RoomTab, string][]
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={styles.tab}
            aria-pressed={tab === id}
            onClick={() => setTab(id)}
          >
            {label}
          </button>
        ))}
      </nav>

      {/* ── Three columns ────────────────────────────────────────────── */}
      <div className={styles.columns} data-tab={tab}>
        <aside className={styles.settingsColumn} aria-label="Lobby settings" data-column="settings">
          <SettingsColumn
            room={room}
            factions={factions}
            factionById={factionById}
            roleActive={role.active}
            isGuest={isGuest}
            rolePax={role.pax}
            links={role.links}
            listed={role.listed}
            openSeats={openSeats}
          />
        </aside>

        <main className={styles.tableColumn} aria-label="Players around the table" data-column="table">
          <h2 className={styles.columnTitle}>Players around the table</h2>
          <div className={styles.seatList}>
            {room.seats.map((seat) => (
              <SeatRow
                key={seat.index}
                seat={seat}
                room={room}
                factionById={factionById}
                bot={botOptions}
                seatFactions={seatFactions}
                factionName={factionName}
                onOpenFaction={setPickerSeat}
              />
            ))}
          </div>

          <div className={styles.startZone}>
            <button
              type="button"
              className={styles.startButton}
              disabled={startDisabled}
              onClick={() => void startGame()}
            >
              {room.submitting ? "Starting…" : "Start game"}
              <span className={styles.startArrow} aria-hidden>
                →
              </span>
            </button>
            <p className={styles.blockers} role="status" aria-live="polite">
              {statusText}
            </p>
            {room.startError && (
              <p className={styles.error} role="alert">
                {room.startError}
              </p>
            )}
          </div>
        </main>

        <aside className={styles.chatColumn} aria-label="Lobby chat column" data-column="chat">
          <LobbyChatPanel
            source={chat}
            disabled={!role.active || spectator}
            disabledReason={
              spectator
                ? "Spectators cannot write in the lobby chat."
                : "Chat is available in a network lobby."
            }
          />
        </aside>
      </div>

      <FactionPickerModal
        seat={pickerSeatData}
        seats={room.seats}
        factions={factions}
        factionById={factionById}
        pax={role.active && isGuest ? role.pax : paxShown}
        onClose={() => setPickerSeat(null)}
        onPick={(index, factionId) => room.pickFaction(index, factionId)}
        onStartingTech={(index, techs) => room.updateSeat(index, { startingTech: techs })}
      />
    </div>
  );
}
