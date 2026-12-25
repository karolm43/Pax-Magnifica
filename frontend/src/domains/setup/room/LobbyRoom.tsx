/*
 * One-screen lobby room (T-0474, draft table T-0527, layout T-0882): top bar (name, host,
 * visibility, invite copy, leave), the settings in one line, then the `DraftTable` grid -
 * the six seat banners with the editor of the selected seat on the left, the faction board
 * in the centre, and the map, the invites, the chat and Start on the right. In Milty the
 * pick order stands on top. Nothing hides behind a tab; under 1100 px the slots collapse to
 * Board / Seats / Map / Chat tabs.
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
import { useEffect, useMemo, useRef, useState } from "react";
import { PaxBadge } from "@/shared/ui/PaxBadge";
import { Button, buttonClass } from "@/ds";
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
import { SettingsStrip } from "./SettingsStrip";
import { SeatRow } from "./SeatRow";
import { SeatEditor } from "./SeatEditor";
import { useSeatTracks } from "./seatTracks";
import { copyLink } from "./copyLink";
import { SeatTools } from "./SeatTools";
import { InviteFriends } from "./InviteFriends";
import { knownMapTiles, tilesWithCentre } from "./knownMap";
import { DraftTable } from "./DraftTable";
import { FactionBoard } from "./FactionBoard.tsx";
import { SeatBoard } from "./SeatBoard";
import {
  deriveMiltyModel,
  miltyMapStringFromLobby,
  miltyPublicFromLobby,
} from "./milty/miltyView";
import { OrderStrip } from "./milty/OrderStrip";
import { SlicesTab } from "./milty/SlicesTab";
import { colorAccent } from "../playerColors";
import { PositionsTab } from "./milty/PositionsTab";
import { useMiltyActions } from "./milty/useMiltyActions";
import styles from "./LobbyRoom.module.css";

type RoomTab = "board" | "seats" | "map" | "chat";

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
  const lobby = useLobby(true);
  const lobbyView = lobby.data;
  const lobbyFailing = lobby.isError || lobby.failureCount > 0;
  const { data: me } = useNetworkMe();
  // Milty (T-0536): the accepted draft rides the lobby view (top level and
  // under `draft`); before acceptance there is none and guests see nothing
  // of the host's preview. The room hook needs the phase for its start
  // blocker, so the public draft is read before it runs.
  const miltyPublic = miltyPublicFromLobby(lobbyView);
  const draftLobbyType = (lobbyView?.draft as { lobbyType?: string } | null | undefined)
    ?.lobbyType;
  const miltyPhaseForRoom =
    miltyPublic?.phase ?? (draftLobbyType === "milty" ? "waiting" : null);
  const room = useLobbyRoom({
    factions,
    seatPositions,
    networkLobby,
    // Start replaces the table's game, so a cached or failing answer never opens it.
    lobbyWaiting: lobby.isFetchedAfterMount && !lobbyFailing && lobbyView?.game_started === false,
    miltyPhase: miltyPhaseForRoom,
  });
  const role = useLobbyRole();
  const spectator = me?.spectator === true;
  const chat = useLobbyChat({
    chatSeq: lobbyView?.chat_seq,
    enabled: role.active && !spectator,
  });
  const { data: engineConfig } = useEngineConfig();
  const { seatFactions, unknownTiles } = useMapSeatInfo();
  const storePax = useSetupStore((s) => s.pax);
  const storeLobbyType = useSetupStore((s) => s.lobbyType);
  const mapString = useSetupStore((s) => s.mapString);
  const lobbyActions = useLobbyActions();
  const miltyActions = useMiltyActions();

  // Milty draft model (T-0536): the whole draft UI derives from the server's
  // public lobby view — no client-only draft state, so a refresh or a server
  // restart re-renders the exact draft. `isMiltyLobby` also covers the
  // not-yet-accepted window (store/draft say Milty, no public draft yet).
  const isMiltyLobby =
    storeLobbyType === "milty" || draftLobbyType === "milty" || miltyPublic !== null;
  const seatLabels = room.seats.map((s) => s.displayName);
  const miltyModel = miltyPublic
    ? deriveMiltyModel(miltyPublic, {
        mySeat: room.mySlot,
        isHost: !room.isGuest,
        seatLabels,
      })
    : null;
  // "Start draft" enablement from the SERVER lobby view when it carries a
  // draft (attempt 2): the local store flips a seat to BOT at once, before
  // the patch flushes — starting then would 422 on the server's copy. The
  // store-based list is only the pre-poll fallback.
  const serverDraftForSeats = (lobbyView?.draft ?? null) as {
    slots?: Array<{ controlType?: string }>;
    owners?: Array<string | null>;
  } | null;
  const emptySeatNumbers =
    serverDraftForSeats?.slots && serverDraftForSeats.slots.length > 0
      ? serverDraftForSeats.slots
          .map((slot, i) =>
            slot.controlType !== "BOT" && (serverDraftForSeats.owners?.[i] ?? null) === null
              ? i + 1
              : null,
          )
          .filter((n): n is number => n !== null)
      : room.seats
          .filter((s) => s.controlType === "HUMAN" && s.owner === null)
          .map((s) => s.index + 1);

  const [tab, setTab] = useState<RoomTab>("board");
  // The selection holds the player's track, not an index: it follows a swap.
  const seatTracks = useSeatTracks(room.seats);
  const [selectedTrack, setSelectedTrack] = useState<number | null>(null);
  const seatsColumn = useRef<HTMLDivElement>(null);
  const [editorFocus, setEditorFocus] = useState(0);
  const [preview, setPreview] = useState<{ factionId: string; seatIndex: number } | null>(null);
  const [copied, setCopied] = useState(false);
  const [nameDraft, setNameDraft] = useState<string | null>(null);
  // Seat rows and the editor share one identity: the player's track plus who owns
  // the seat, so an open popover or a draft never passes to the next person (T-0924).
  const seatKey = (index: number) =>
    `${seatTracks[index]}:${room.seats[index]?.owner ?? ""}`;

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
    if (link && (await copyLink(link))) setCopied(true);
  };

  const startGame = async () => {
    if (await room.start()) await onStarted?.();
  };

  const factionName = (id: string) => factionById.get(id)?.name ?? id;

  // Active seat: the host's selection (own seat by default), a guest's own
  // seat always. A selected player who is gone gives it back to the own seat.
  const ownSeat = Math.min(room.mySlot ?? 0, Math.max(room.seats.length - 1, 0));
  const followedSeat = selectedTrack === null ? -1 : seatTracks.indexOf(selectedTrack);
  const activeSeat = isGuest || followedSeat < 0 ? ownSeat : followedSeat;
  // An admin guest edits nothing more than any guest, but may open another guest's seat to
  // remove them until the game starts (T-0921): only the editor follows that selection.
  const adminGuest =
    isGuest && me?.admin === true && !me.host && lobbyView?.game_started === false;
  const canRemove = (index: number) => {
    const owner = room.seats[index]?.owner ?? null;
    if (owner === null || owner === "host") return false;
    return !isGuest || (adminGuest && index !== room.mySlot);
  };
  const editedSeat = adminGuest && canRemove(followedSeat) ? followedSeat : activeSeat;
  const selectSeat = (index: number) => {
    if (isGuest && !adminGuest) return;
    setSelectedTrack(seatTracks[index] ?? null);
  };
  // Keyboard: Enter on a seat's name goes to its editor, Escape there comes back.
  const editSeat = (index: number) => {
    selectSeat(index);
    setEditorFocus((n) => n + 1);
  };
  useEffect(() => {
    if (editorFocus === 0) return;
    const editor = seatsColumn.current?.querySelector("[data-seat-editor]");
    const field =
      editor?.querySelector<HTMLElement>("input") ??
      editor?.querySelector<HTMLElement>("button:not(:disabled)");
    field?.focus();
  }, [editorFocus]);
  const leaveEditor = () =>
    seatsColumn.current?.querySelector<HTMLElement>("[data-active] [data-seat-name]")?.focus();
  // Milty: the board acts for the seat whose turn it is (the host may act
  // for any seat, a guest only for their own — the synthesized seats below
  // carry that as `canEdit`); Random: the selected seat, as before.
  const boardActiveSeat = miltyModel?.actingSeat ?? activeSeat;
  const openTilePreview = (factionId: string) =>
    setPreview({ factionId, seatIndex: boardActiveSeat });
  const openPlatePreview = (seatIndex: number, factionId: string) => {
    selectSeat(seatIndex);
    setPreview({ factionId, seatIndex });
  };

  // ── Milty board/map derivations ────────────────────────────────────────
  // The Factions board reads taken/banned from the draft picks, not the
  // slots (the server fixes slot factions while a draft exists): synthesize
  // display seats whose faction is the drafted one and whose `canEdit` is
  // the acting seat only. The map's home corners are the draft positions:
  // synthesized slots sit their holder at corner `position - 1`.
  const miltyBoardSeats =
    miltyModel && miltyPublic
      ? room.seats.map((seat) => {
          const summary = miltyModel.seatSummaries[seat.index];
          const editable =
            miltyModel.actingSeat === seat.index &&
            (miltyModel.currentAction === "ban" || miltyModel.canPickFaction);
          return {
            ...seat,
            factionId: summary?.factionId ?? "",
            canEdit: editable,
          };
        })
      : // Before acceptance (or in Random) the board is preview-only for
        // Milty: no seat is editable until the draft exists and it is theirs.
        isMiltyLobby
        ? room.seats.map((seat) => ({ ...seat, factionId: "", canEdit: false }))
        : room.seats;
  const miltyPoolFactions =
    miltyPublic && isMiltyLobby
      ? factions.filter((f) => miltyPublic.factions.includes(f.id))
      : factions;
  const miltyBannedLabels = miltyModel
    ? new Map(
        [...miltyModel.bannedBy.entries()].map(([factionId, seat]) => [
          factionId,
          `seat ${seat + 1} (${seatLabels[seat] ?? `seat ${seat + 1}`})`,
        ]),
      )
    : undefined;
  // Map corners by REAL lobby seat index (attempt 2): `slots` passed to
  // SeatBoard stay in seat order; each corner names the seat holding that
  // draft position. Pickable only when the acting seat still needs a
  // position and the corner is free — taken/off-turn homes are disabled.
  const miltyCorners = miltyModel
    ? {
        occupantsByCorner: Array.from({ length: 6 }, (_, i) => {
          const taker = miltyModel.positionTaker.get(i + 1);
          return taker !== undefined ? taker : null;
        }),
        pickableByCorner: Array.from(
          { length: 6 },
          (_, i) => miltyModel.canPickPosition && !miltyModel.positionTaker.has(i + 1),
        ),
      }
    : undefined;
  const miltySeatFactionsByPosition: (string | null)[] = Array.from({ length: 6 }, (_, i) => {
    const taker = miltyModel?.positionTaker.get(i + 1);
    const summaries = miltyModel?.seatSummaries;
    return taker !== undefined && summaries ? (summaries[taker]?.factionId ?? null) : null;
  });
  const miltySpeakerSeat = miltyModel?.positionTaker.get(1) ?? null;
  const mapTiles = isMiltyLobby
    ? tilesWithCentre(miltyMapStringFromLobby(lobbyView, miltyPublic), engineConfig)
    : knownMapTiles(mapString, engineConfig);
  const mapHint = miltyModel
    ? "Slices fill in around each drafted home. Click a home on your turn to take that position."
    : mapTiles
      ? "Click a home to seat the selected player there."
      : "The systems are drawn when the game starts. Click a home to seat the selected player there.";

  const miltySeatRowProps = (index: number) => {
    if (!miltyModel) return null;
    const summary = miltyModel.seatSummaries[index];
    if (!summary) return null;
    return {
      sliceLabel: summary.sliceLabel,
      factionId: summary.factionId,
      position: summary.position,
      isSpeaker: summary.isSpeaker,
      isCurrent: summary.isCurrent,
      controlsLocked: miltyModel.phase !== "waiting",
    };
  };

  const miltyPickFaction = (seatIndex: number, factionId: string): boolean => {
    if (!miltyModel) return false;
    if (miltyModel.currentAction === "ban" && miltyModel.canBan) {
      void miltyActions.ban(factionId, seatIndex);
      return true;
    }
    if (miltyModel.canPickFaction) {
      void miltyActions.pick("faction", factionId, seatIndex);
      return true;
    }
    return false;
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

  const startDisabled = isGuest || room.networkStartBlocked || blockers.length > 0 || room.submitting;
  // Attempt 2: one blocker per line/sentence (the joined string glued
  // period-less blockers together without punctuation).
  const statusText = networkLobby && lobbyFailing
    ? "The lobby is not answering."
    : isGuest
      ? "Waiting for the host to start the game."
      : room.networkStartBlocked
        ? lobbyView?.game_started === true
          ? "The game has already started."
          : "Waiting for the lobby…"
        : blockers.length > 0
          ? null
          : "Everyone is ready — the host can start the game.";

  return (
    <div className={styles.stage}>
      {/* ── Top bar ─────────────────────────────────────────────────── */}
      <header className={styles.topBar}>
        <button type="button" className={styles.backButton} onClick={onExit}>
          {/* Public mode (T-0837): no "Close lobby" — the table is left, not closed. */}
          {!role.active ? "← Back" : isGuest || me?.public === true ? "← Leave lobby" : "← Close lobby"}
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

        <Button
          variant="default"
          disabled={role.links.length === 0}
          onClick={() => void copyInvite()}
        >
          {copied ? "Invite link copied" : "Copy invite link"}
        </Button>

        <SetupToolbar onSettings={onSettings} />
      </header>

      <SettingsStrip room={room} factions={factions} pax={paxShown} />

      {/* ── Tabs (only rendered visibly under 1100 px) ───────────────── */}
      <nav className={styles.tabs} aria-label="Lobby room sections">
        {(
          [
            ["board", "Board"],
            ["seats", "Seats"],
            ["map", "Map"],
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

      {/* ── Draft table ──────────────────────────────────────────────── */}
      <div className={styles.columns} data-tab={tab}>
        <DraftTable
          orderStrip={
            isMiltyLobby ? (
              miltyModel && miltyPublic ? (
                <OrderStrip
                  model={miltyModel}
                  seatLabels={seatLabels}
                  isHost={!room.isGuest}
                  emptySeats={emptySeatNumbers}
                  onStartDraft={() => void miltyActions.startDraft()}
                  startPending={miltyActions.pending}
                  startError={miltyActions.error}
                />
              ) : (
                <section className={styles.spectatorNote} aria-label="Draft order">
                  <p className={styles.blockers} role="status">
                    Waiting for the host to accept the Milty draft — slices and factions appear here
                    for everyone once they are accepted.
                  </p>
                </section>
              )
            ) : undefined
          }
          seats={
            <div className={styles.seatsInner} ref={seatsColumn}>
              <SeatTools room={room} factionById={factionById} />
              <div className={styles.seatList}>
                {room.seats.map((seat) => (
                  <SeatRow
                    key={seatKey(seat.index)}
                    seat={seat}
                    room={room}
                    factionById={factionById}
                    seatFactions={seatFactions}
                    factionName={factionName}
                    onOpenFaction={openPlatePreview}
                    onSelectSeat={selectSeat}
                    onEditSeat={editSeat}
                    canOpen={adminGuest && canRemove(seat.index)}
                    active={seat.index === editedSeat}
                    isSpeaker={
                      miltyModel
                        ? (miltyModel.seatSummaries[seat.index]?.isSpeaker ?? false)
                        : room.settings.speakerIndex === seat.index
                    }
                    milty={miltySeatRowProps(seat.index)}
                  />
                ))}
              </div>
              {room.seats[editedSeat] && (
                <SeatEditor
                  // Another player in the seat starts with an empty editor.
                  key={seatKey(editedSeat)}
                  onLeave={leaveEditor}
                  seat={room.seats[editedSeat]}
                  room={room}
                  bot={botOptions}
                  canReorder={!isGuest && !miltyModel}
                  controlsLocked={miltySeatRowProps(editedSeat)?.controlsLocked === true}
                  canRemove={canRemove(editedSeat)}
                />
              )}
            </div>
          }
          tabs={
            isMiltyLobby
              ? [
                  {
                    id: "slices",
                    label: "Slices",
                    content: miltyModel && miltyPublic ? (
                      <SlicesTab
                        seatColors={room.seats.map((seat) => colorAccent(seat.color))}
                        slices={miltyPublic.slices}
                        model={miltyModel}
                        seatLabels={seatLabels}
                        pending={miltyActions.pending}
                        onPick={(sliceIndex) => {
                          if (miltyModel.actingSeat !== null)
                            void miltyActions.pick("slice", sliceIndex, miltyModel.actingSeat);
                        }}
                      />
                    ) : (
                      <p className={styles.mapHint} role="status">
                        Waiting for the host to accept the Milty draft.
                      </p>
                    ),
                  },
                  {
                    id: "factions",
                    label: "Factions",
                    content: miltyPublic ? (
                      <FactionBoard
                        factions={miltyPoolFactions}
                        factionById={factionById}
                        seats={miltyBoardSeats}
                        activeSeat={boardActiveSeat}
                        drawTwo={false}
                        pax={paxShown}
                        onPick={miltyPickFaction}
                        previewFactionId={preview?.factionId ?? null}
                        previewSeatIndex={preview?.seatIndex ?? null}
                        onTileOpen={openTilePreview}
                        onPreviewNavigate={(factionId) =>
                          setPreview((current) =>
                            current ? { ...current, factionId } : current,
                          )
                        }
                        onPreviewClose={() => setPreview(null)}
                        bannedFactions={miltyBannedLabels}
                        pickLabel={miltyModel?.phase === "banning" ? "Ban faction" : undefined}
                        hideRandom
                      />
                    ) : (
                      <p className={styles.mapHint} role="status">
                        Waiting for the host to accept the Milty draft.
                      </p>
                    ),
                  },
                  {
                    id: "positions",
                    label: "Positions",
                    content: miltyModel ? (
                      <PositionsTab
                        model={miltyModel}
                        seatLabels={seatLabels}
                        pending={miltyActions.pending}
                        onPick={(position) => {
                          if (miltyModel.actingSeat !== null)
                            void miltyActions.pick("position", position, miltyModel.actingSeat);
                        }}
                      />
                    ) : (
                      <p className={styles.mapHint} role="status">
                        Waiting for the host to accept the Milty draft.
                      </p>
                    ),
                  },
                ]
              : [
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
                ]
          }
          map={
            <>
              <SeatBoard
                slots={room.seats.map((s) => s.slot)}
                activeIndex={miltyModel ? boardActiveSeat : activeSeat}
                onPickSeat={(corner) =>
                  miltyModel
                    ? miltyModel.canPickPosition &&
                      miltyModel.actingSeat !== null &&
                      !miltyModel.positionTaker.has(corner + 1) &&
                      void miltyActions.pick("position", corner + 1, miltyModel.actingSeat)
                    : room.pickSeatPosition(activeSeat, corner)
                }
                seatFactions={miltyModel ? miltySeatFactionsByPosition : seatFactions}
                factionName={factionName}
                speakerIndex={miltyModel ? miltySpeakerSeat : room.settings.speakerIndex}
                tileLayer={mapTiles ?? undefined}
                milty={miltyCorners}
              />
              <p className={styles.mapHint}>{mapHint}</p>
            </>
          }
          side={
            <>
              {/* Invites matter only while a seat is open; a solo game never shows them. */}
              {role.active && !isGuest && openSeats > 0 && (
                <InviteFriends links={role.links} listed={role.listed} />
              )}
              <div className={styles.chat}>
                <LobbyChatPanel
                  source={chat}
                  disabled={!role.active || spectator}
                  disabledReason="Chat is available in a network lobby."
                />
              </div>
            </>
          }
          start={
            <div className={styles.startZone}>
              {statusText !== null ? (
                <p className={styles.blockers} role="status" aria-live="polite">
                  {statusText}
                </p>
              ) : (
                <ul className={styles.blockers} role="status" aria-live="polite">
                  {blockers.map((blocker) => (
                    <li key={blocker}>{blocker.endsWith(".") ? blocker : `${blocker}.`}</li>
                  ))}
                </ul>
              )}
              {room.startError && (
                <p className={styles.error} role="alert">
                  {room.startError}
                </p>
              )}
              {networkLobby && lobbyFailing && (
                <Button type="button" variant="default" onClick={() => void lobby.refetch()}>
                  Try again
                </Button>
              )}
              <button
                type="button"
                className={buttonClass("primary", "lg", styles.startButton)}
                disabled={startDisabled}
                onClick={() => void startGame()}
              >
                {room.submitting ? "Starting…" : "Start game"}
              </button>
            </div>
          }
        />
      </div>
    </div>
  );
}
