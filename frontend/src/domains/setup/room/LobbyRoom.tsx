/*
 * One-screen lobby room (T-0474), reshaped as a draft table in T-0527:
 * after creating or joining a lobby the players land here — top bar (name,
 * host, visibility, invite copy, leave), then the `DraftTable` grid: seats
 * left (each seat's picks, Start button under them), the Factions board in
 * the centre tabs, the fixed map on the right with settings/chat tabs
 * under it, and a pick-order strip slot on top (empty in Standard). Under
 * 1100 px the slots collapse to Board / Seats / Map / Settings / Chat tabs.
 *
 * Clicking a faction tile (or a seat plate with a faction set) opens the
 * full-screen faction preview, where the faction is chosen for the active
 * seat: a guest always for their own seat, the host for the seat selected
 * in the seat list (own seat by default; bots too).
 *
 * All state comes from the T-0473 hooks (`useLobbyRoom`, `useLobbyChat`) and
 * the setup store; this file only lays the screen out and forwards picks.
 * Guests see the host's settings read-only and edit only their own seat;
 * spectators are not in the room — they watch the running game instead.
 */
import { useMemo, useState } from "react";
import { PaxBadge } from "@/shared/ui/PaxBadge";
import { Tabs } from "@/ds";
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
import { DraftTable } from "./DraftTable";
import { FactionBoard } from "./FactionBoard.tsx";
import { SeatBoard } from "./SeatBoard";
import styles from "./LobbyRoom.module.css";

type RoomTab = "board" | "seats" | "map" | "settings" | "chat";
type SideTab = "settings" | "chat";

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

  const [tab, setTab] = useState<RoomTab>("board");
  const [sideTab, setSideTab] = useState<SideTab>("settings");
  const [selectedSeat, setSelectedSeat] = useState<number | null>(null);
  const [preview, setPreview] = useState<{ factionId: string; seatIndex: number } | null>(null);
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

  const factionName = (id: string) => factionById.get(id)?.name ?? id;

  // Active seat: the host's selection (own seat by default), a guest's own
  // seat always. Clamped into the current seat count (players can shrink).
  const ownSeat = room.mySlot ?? 0;
  const activeSeat =
    room.seats.length === 0
      ? 0
      : Math.min(Math.max(isGuest ? ownSeat : (selectedSeat ?? ownSeat), 0), room.seats.length - 1);
  const selectSeat = (index: number) => {
    if (isGuest) return;
    setSelectedSeat(index);
  };
  const openTilePreview = (factionId: string) =>
    setPreview({ factionId, seatIndex: activeSeat });
  const openPlatePreview = (seatIndex: number, factionId: string) => {
    selectSeat(seatIndex);
    setPreview({ factionId, seatIndex });
  };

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
            ["board", "Board"],
            ["seats", "Seats"],
            ["map", "Map"],
            ["settings", "Settings"],
            ["chat", "Chat"],
          ] as [RoomTab, string][]
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            className={styles.tab}
            aria-pressed={tab === id}
            onClick={() => {
              setTab(id);
              if (id === "settings" || id === "chat") setSideTab(id);
            }}
          >
            {label}
          </button>
        ))}
      </nav>

      {/* ── Draft table ──────────────────────────────────────────────── */}
      <div className={styles.columns} data-tab={tab}>
        <DraftTable
          seats={
            <div className={styles.seatsInner}>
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
                    onOpenFaction={openPlatePreview}
                    onSelectSeat={selectSeat}
                    active={seat.index === activeSeat}
                    isSpeaker={room.settings.speakerIndex === seat.index}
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
            </div>
          }
          tabs={[
            {
              id: "factions",
              label: "Factions",
              content: (
                <FactionBoard
                  factions={factions}
                  factionById={factionById}
                  seats={room.seats}
                  activeSeat={activeSeat}
                  drawTwo={room.settings.drawTwo}
                  pax={paxShown}
                  onPick={(index, factionId) => room.pickFaction(index, factionId)}
                  onStartingTech={(index, techs) =>
                    room.updateSeat(index, { startingTech: techs })
                  }
                  previewFactionId={preview?.factionId ?? null}
                  previewSeatIndex={preview?.seatIndex ?? null}
                  onTileOpen={openTilePreview}
                  onPreviewNavigate={(factionId) =>
                    setPreview((current) =>
                      current ? { ...current, factionId } : current,
                    )
                  }
                  onPreviewClose={() => setPreview(null)}
                />
              ),
            },
          ]}
          map={
            <>
              <SeatBoard
                slots={room.seats.map((s) => s.slot)}
                activeIndex={activeSeat}
                onPickSeat={(seat) => room.pickSeatPosition(activeSeat, seat)}
                seatFactions={seatFactions}
                factionName={factionName}
                speakerIndex={room.settings.speakerIndex}
              />
              <p className={styles.mapHint}>
                Map preview — click a seat to move the selected seat&apos;s home position
                there.
              </p>
            </>
          }
          side={
            <Tabs
              value={sideTab}
              onChange={(value) => setSideTab(value === "chat" ? "chat" : "settings")}
              className={styles.sideTabs}
            >
              <Tabs.List aria-label="Settings and chat">
                <Tabs.Tab value="settings">Settings</Tabs.Tab>
                <Tabs.Tab value="chat">Chat</Tabs.Tab>
              </Tabs.List>
              <Tabs.Panel value="settings" className={styles.settingsPanel}>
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
              </Tabs.Panel>
              <Tabs.Panel value="chat" className={styles.chatPanel}>
                <LobbyChatPanel
                  source={chat}
                  disabled={!role.active || spectator}
                  disabledReason={
                    spectator
                      ? "Spectators cannot write in the lobby chat."
                      : "Chat is available in a network lobby."
                  }
                />
              </Tabs.Panel>
            </Tabs>
          }
        />
      </div>
    </div>
  );
}
