import { useEffect, useMemo, useRef, useState, type PointerEvent as ReactPointerEvent, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { IconChevronDown, IconChevronUp, IconX } from "@tabler/icons-react";
import { playUi } from "@/shared/audio/uiSounds";
import { DecisionFrame } from "@/shared/ui/DecisionFrame";
import { DecisionRank } from "@/shared/ui/DecisionFrame/decisionRows";
import { fetchJson } from "@/api/fetchJson";
import { useActivityFeed } from "@/api/useBoardEditor";
import { useGameState } from "@/api/useGameState";
import { useOpenWindows } from "@/api/useOpenWindows";
import type { FactionComponentKind } from "@/api/useFactionComponents";
import { DEFAULT_GAME_ID } from "@/config";
import { FactionComponentUseModal } from "@/domains/game-shell/components/TurnControls/FactionComponentUseModal";
import { ActionCardPlayModal } from "@/domains/game-shell/components/TurnControls/ActionCardPlayModal";
import { canActAs, useNetworkMe } from "@/domains/network/useNetworkMe";
import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { HandReactionRows, type HandPlay } from "./HandReactionPrompts";
import { DecisionColumn, MANDATORY_RANK, OFFER_RANK, TRADE_RANK } from "./DecisionColumn";
import { ReactionDecision, useReactionWindows } from "./ReactionDecision";
import { TransactionOfferPrompt, tradingTableRows } from "./TransactionOfferPrompt";
import { humanHandOwners } from "./handReactions";
import { controlsAllSeats, OfferCard, useDecisionOffers } from "./OffersModal";
import { isResearchOffer } from "./ResearchOfferOverlay";
import { useDraggablePanel } from "@/hooks/useDraggablePanel";
import { DraggablePill } from "@/shared/ui/DraggablePill";
import { useAfterDice } from "@/domains/dice/diceGate";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { PHASE_WINDOW_SELECTOR, useDomPresence } from "@/hooks/useDecisionZone";
import { useBattleDecisionSlot } from "@/domains/battle/battleDecisionSlot";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import {
  activateDismissalGame,
  dismissPromptKey,
  dismissedPromptKeysFor,
  pruneDismissedPromptKeys,
  reactionCoversPlayer,
  useDismissalStoreVersion,
  type ReactionComponent,
} from "@/domains/game-shell/components/BottomHandDock/reactionPlayables";
import { useHandBusy } from "@/domains/game-shell/components/BottomHandDock/useWindowRelease";
import { buttonClass } from "@/ds";
import { getPortalRoot } from "@/ds/overlays";
import styles from "./AbilityPrompts.module.css";

/*
 * „Available now” (RULES.md 62.0): zdolności typu „During X: you may…” (bohater Sardakk po ruchu,
 * G'hom Sek'kus przy lądowaniu, Munitions Reserves po rzucie, Doctor Sucaban przy badaniu…) nie
 * są reakcją na zdarzenie, więc silnik nie tworzy dla nich oferty. Ta karta pokazuje je SAMA,
 * gdy tylko robią się użyteczne - gracz nie musi ich szukać w menu lidera.
 */

/**
 * One shared available-now row shape (T-0423 attempt 2): a reaction offers its "Use <component>"
 * from the same rows this center frames, so the type lives with `reactionPlayables.ts`.
 */
export type AvailableNow = ReactionComponent;

const KIND_LABEL: Record<FactionComponentKind, string> = {
  leader: "Leader",
  ability: "Faction ability",
  breakthrough: "Breakthrough",
  technology: "Faction technology",
};

export const promptKey = (row: AvailableNow): string =>
  `${row.player_id}:${row.kind}:${row.component_id}`;

/**
 * Rows the center actually shows: not dismissed, mine in a network game, and not already
 * offered by an open reaction for that player (T-0423 attempt 2): the same decision must not
 * be asked twice. `hidesFor` decides per owner whether a reaction covers them at this screen.
 */
export function visibleAvailableNow(
  rows: AvailableNow[],
  opts: {
    dismissed: Set<string>;
    /**
     * My seat in a network game; empty/missing means NO seat (spectator or seatless
     * host, T-0514) and shows nothing - unless `showAll` explicitly opts in.
     */
    mySeat: string | null;
    /** Explicit "every row" opt-in for local/solo play (several humans, one screen). */
    showAll?: boolean;
    hidesFor: (playerId: string) => boolean;
  },
): AvailableNow[] {
  return rows.filter(
    (row) =>
      !opts.dismissed.has(promptKey(row)) &&
      Boolean(opts.showAll || (opts.mySeat && row.player_id === opts.mySeat)) &&
      !opts.hidesFor(row.player_id),
  );
}

/**
 * Ile decyzji czeka w centrum, gdy ustępuje ono oknu fazy (pastylka „+N”, U3): oferty (bez okna
 * badania - ono ma własne pełne okno), zdolności „Available now” i zaproszenia do stołu transakcji.
 * Znaczniki „Ready” i okna czasowe to informacja, nie decyzja - nie liczą się.
 */
export function waitingDecisions(parts: { offers: number; moments: number; invites: number }): number {
  return parts.offers + parts.moments + parts.invites;
}

/**
 * CENTRUM DECYZJI - jedno miejsce na wszystko, co gracz może / musi zrobić TERAZ (prawy górny róg,
 * przeciągalne, zwijane do pastylki): bieżąca decyzja (oferta, wybór celu), propozycja transakcji,
 * karty z ręki z otwartym oknem i zdolności „Available now”. Wszystko jako karty o jednym
 * wyglądzie, w jednej kolumnie (``DecisionColumn``): reactions first, then what blocks the game,
 * trade offers and optional prompts; one is open, the others are rows. Nothing pending = no column.
 */
export function DecisionCenter() {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const { data, refetch } = useQuery({
    queryKey: ["factionComponentAvailableNow"],
    staleTime: 0,
    queryFn: async () =>
      (
        await fetchJson<{ components: AvailableNow[] }>(
          "/bot/faction-component/available-now",
          "available abilities",
        )
      ).components,
  });
  const [using, setUsing] = useState<AvailableNow | null>(null);
  const [playing, setPlaying] = useState<HandPlay | null>(null);
  // The reaction window the open form belongs to; null = the form does not depend on one.
  const [formWindow, setFormWindow] = useState<string | null>(null);
  const closeForm = () => {
    setPlaying(null);
    setUsing(null);
    setFormWindow(null);
  };
  const [minimized, setMinimized] = useState(false);
  const drag = useDraggablePanel("decisions-column");
  const { data: me } = useNetworkMe();
  // Gra sieciowa: widzę tylko decyzje MOJEGO miejsca (cudze okna nic mi nie dają). Brak
  // miejsca w grze sieciowej (widz / gospodarz bez miejsca) nie pokazuje NIC; lokalnie/solo
  // jawny `showAll` pokazuje decyzje każdego człowieka przy tym ekranie (T-0514).
  const mySeat = me?.network ? (me.player_id ?? "") : null;
  // Conservative while `/network/me` loads (like `useIsHost`): never flash every
  // offer to a network client before we know whether it even has a seat (attempt 2).
  // Host test mode (network host with no seat) controls every seat - the top bar names
  // every pending offer as "Your move", so its offers must be shown too (T-0707).
  const showAll = controlsAllSeats(me);
  // Battle window open: the panel is docked in its centre column (never over a fleet), and
  // the offer ids it already shows itself (`handled`) are excluded here - a battle offer
  // is listed exactly once (T-0514).
  const battleSlot = useBattleDecisionSlot((s) => s.node);
  const battleHandled = useBattleDecisionSlot((s) => s.handled);
  const offer = useDecisionOffers(mySeat, battleHandled, { showAll });
  const research = offer.first !== null && isResearchOffer(offer.first);
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  // Okna czasowe otwarte teraz - jawne, dla wszystkich (RULES.md 54.9).
  const { data: windowsData } = useOpenWindows(gameState);
  const openWindows = useMemo(() => windowsData ?? [], [windowsData]);

  // Każda zmiana stanu gry może otworzyć albo zamknąć okno zdolności.
  useEffect(() => {
    void refetch();
  }, [gameState, refetch]);

  const available = useMemo(() => data ?? [], [data]);
  // Component "Not now" dismissals live in the shared per-game store (T-0514), not in
  // local state: they survive a remount of this center within the game, and a dismissal
  // in game A never hides the same component in game B. The version counter re-renders
  // this center whenever any dismissal changes; the set below reads each owner's bucket.
  const dismissalVersion = useDismissalStoreVersion();
  useEffect(() => {
    activateDismissalGame(gameId);
    for (const playerId of new Set(available.map((r) => r.player_id))) {
      pruneDismissedPromptKeys(
        playerId,
        available.filter((r) => r.player_id === playerId).map(promptKey),
        gameId,
        // Only the component namespace: the hand owner's prune keeps its own keys,
        // and this one must not delete hand-card dismissals (attempt 2).
        "component",
      );
    }
  }, [available, gameId]);
  const dismissed = useMemo(() => {
    void dismissalVersion;
    const keys = new Set<string>();
    for (const playerId of new Set(available.map((r) => r.player_id))) {
      for (const key of dismissedPromptKeysFor(playerId, gameId)) keys.add(key);
    }
    return keys;
  }, [available, dismissalVersion, gameId]);

  // Reactions are asked of the desk player: hide the duplicate frame/chip only for that same
  // viewer while a reaction asks them; every other owner's rows keep showing here.
  // A client without a seat has a desk too (the player whose turn it is), but it may not answer for them.
  const deskPlayer = useDeskPlayer();
  const desk = canActAs(me, deskPlayer?.discordId) ? deskPlayer : undefined;
  const deskPlayerId = desk?.discordId ?? null;
  const handBusy = useHandBusy((s) => s.busy);
  const windows = useReactionWindows(gameId, deskPlayerId, handBusy || playing !== null || using !== null);
  const live = Boolean(desk) && windows.live;
  const formOver = formWindow !== null && !windows.asking.includes(formWindow);
  const visible = visibleAvailableNow(available, {
    dismissed,
    mySeat,
    showAll,
    hidesFor: (playerId) => reactionCoversPlayer(gameState, deskPlayerId, playerId),
  });
  const moments = visible.filter((row) => !row.standing);
  const standing = visible.filter((row) => row.standing);
  const dismiss = (row: AvailableNow) =>
    dismissPromptKey(row.player_id, promptKey(row), gameId);
  const { data: feed } = useActivityFeed();
  // Lokalnie (kilku ludzi przy jednym ekranie) podpisujemy, czyja to zdolność.
  const severalHumans = new Set(available.map((r) => r.player_id)).size > 1 ||
    Object.values(feed?.players ?? {}).filter((p) => !p.is_bot).length > 1;
  const playerName = (id: string) => feed?.players[id]?.display_name ?? id;
  const owner = (id: string) =>
    severalHumans ? <PlayerTag playerId={id} size={13} fallback={playerName(id)} /> : null;
  // Okna reakcji kart z ręki: ręce ludzi przy tym ekranie (sieć: tylko moja).
  const handOwners = humanHandOwners(me, feed?.players);
  const severalHands = handOwners.length > 1;
  // Nowe decyzje po rzucie (np. „po wygranej walce”) czekają, aż kości wylądują - okno nie
  // może zdradzić wyniku wcześniej niż stół (``diceGate``).
  const offerReady = useAfterDice(offer.first?.id ?? "");
  const momentsReady = useAfterDice(moments.map(promptKey).join("|"));
  const handReady = useAfterDice(openWindows.map((w) => w.key).join("|"));

  const offerId = offer.first && !research && offerReady ? offer.first.id : null;
  const lastNotifiedOffer = useRef<string | null | undefined>(undefined);
  useEffect(() => {
    if (lastNotifiedOffer.current === undefined) {
      lastNotifiedOffer.current = offerId;
      return;
    }
    if (offerId && offerId !== lastNotifiedOffer.current) playUi("notify");
    lastNotifiedOffer.current = offerId;
  }, [offerId]);

  // Jedna strefa decyzji (U3): przy otwartym oknie fazy (status, Rada, karta strategii) centrum
  // nie jest drugim oknem - czeka jako pastylka „+N”; klik pokazuje je na chwilę (`peek`), a po
  // zamknięciu okna fazy wraca samo.
  const phaseOpen = useDomPresence(PHASE_WINDOW_SELECTOR);
  const [peek, setPeek] = useState(false);
  useEffect(() => {
    if (!phaseOpen) setPeek(false);
  }, [phaseOpen]);
  const yielded = phaseOpen && !peek;
  const invites = tradingTableRows(gameState?.transactionTables, handOwners, me).length;
  const waiting = waitingDecisions({
    offers: offer.first && !research ? 1 + offer.queued : 0,
    moments: moments.length,
    invites,
  });
  // A relic or exploration scene lies over the battle: a live reaction leaves the battle's column for it.
  const sceneOpen = useDomPresence("[data-fullscreen-overlay][data-blocking-scene]");
  const slot = live && sceneOpen ? null : battleSlot;
  const docked = slot !== null;
  const folded = (minimized && !docked) || yielded;
  const formOpen = using !== null || playing !== null;
  const showPill = ((minimized && !docked) || (yielded && waiting > 0)) && !formOpen && !live;

  // A spectator watches only: no offer, invite or available-now row is actionable for them
  // (the server already sends none; this keeps the center from ever offering one).
  const spectator = useIsSpectator();
  if (spectator) return null;
  const offerCard =
    offer.first && !research && offerReady ? <OfferCard offer={offer.first} queued={offer.queued} /> : null;

  return (
    <>
      {/* Decyzja badania = pełne okno badania (poza kolumną). */}
      {offer.first && research && offerReady && <OfferCard offer={offer.first} queued={offer.queued} />}
      {showPill && (
        <DraggablePill
          storageKey="decisionCenter.pill.v1"
          className={styles.pill}
          title={yielded ? "Decisions waiting - the phase window goes first. Show them" : "Show decisions"}
          onRestore={() => {
            setMinimized(false);
            if (yielded) setPeek(true);
          }}
        >
          <IconChevronUp size={15} aria-hidden="true" />
          <span>Decisions</span>
          {waiting > 0 && (
            <span
              className={styles.pillCount}
              data-required={(offer.first && !research && offer.first.mandatory) || undefined}
              aria-label={`${waiting} waiting`}
            >
              +{waiting}
            </span>
          )}
        </DraggablePill>
      )}
      {/* Kolumna chowa się na czas formularza, który z niej otwarto (nie zasłania wyborów),
          i ustępuje oknu fazy (czeka jako pastylka „+N”). Pusta kolumna nie rysuje się wcale.
          A live reaction keeps it on the screen: then only the reaction beside the form, or the
          other decisions as rows. */}
      {(live || (!formOpen && !folded)) &&
        createPortal(
          <DecisionColumn
            dragging={drag.isDragging}
            // Slot HUD „prawa góra" (hooks/useHudMetric.ts) - trasa ruchu startuje obok.
            hudSlot={drag.isMoved || docked ? undefined : "decisions"}
            docked={docked}
            style={docked ? undefined : drag.style}
            onDragStart={drag.onHandlePointerDown}
            onDragReset={drag.reset}
            onMinimize={() => {
              setMinimized(true);
              setPeek(false);
            }}
            live={live}
            rowsOnly={folded}
            reactions={
              live && desk && (
                <ReactionDecision
                  gameId={gameId}
                  viewer={desk}
                  windows={windows}
                  components={available}
                  onPlayCard={(play) => {
                    setPlaying({ ...play, playerId: desk.discordId });
                    // Hold (43.4) goes back to its own, earlier step.
                    setFormWindow(play.seq === undefined ? (windows.asking[0] ?? null) : null);
                  }}
                  onUseComponent={(component) => {
                    setUsing(component);
                    setFormWindow(windows.asking[0] ?? null);
                  }}
                />
              )
            }
            required={!formOpen && (
              <>
                {/* The engine waits for this answer (mandatory or "may") - it blocks the game. */}
                {offerCard && offer.first?.mandatory && (
                  <DecisionRank value={MANDATORY_RANK}>{offerCard}</DecisionRank>
                )}
                <DecisionRank value={TRADE_RANK}>
                  <TransactionOfferPrompt
                    gameState={gameState}
                    handOwners={handOwners}
                    nameOf={playerName}
                  />
                </DecisionRank>
                {offerCard && !offer.first?.mandatory && (
                  <DecisionRank value={OFFER_RANK}>{offerCard}</DecisionRank>
                )}
              </>
            )}
            optional={!formOpen && (
              <>
                {handReady && handOwners.map((id) => (
                  <HandReactionRows
                    key={id}
                    gameId={gameId}
                    playerId={id}
                    owner={severalHands ? <PlayerTag playerId={id} size={13} fallback={playerName(id)} /> : null}
                    onPlay={setPlaying}
                  />
                ))}
                {momentsReady && moments.map((row) => (
                  <DecisionFrame
                    key={promptKey(row)}
                    ariaLabel={`Available now: ${row.name}`}
                    kind={
                      <>
                        Available now · {KIND_LABEL[row.kind]}
                        {owner(row.player_id) && <> · {owner(row.player_id)}</>}
                      </>
                    }
                    title={row.name}
                    text={row.text}
                    onSkip={() => dismiss(row)}
                    skipLabel="Not now"
                    onUse={() => setUsing(row)}
                    useLabel={`Use ${row.name}`}
                    // Enter/Esc należą do bieżącej oferty (jedna decyzja naraz w kolumnie).
                    shortcuts={false}
                  />
                ))}
                {standing.map((row) => (
                  <StandingChip
                    key={promptKey(row)}
                    row={row}
                    owner={owner(row.player_id)}
                    onUse={() => setUsing(row)}
                    onHide={() => dismiss(row)}
                    onDragStart={drag.onHandlePointerDown}
                    onDragReset={drag.reset}
                  />
                ))}
              </>
            )}
          />,
          // The modal root: card texts on hover (its tooltips) lie above the panel.
          slot ?? getPortalRoot() ?? document.body,
        )}
      {playing && (
        <ActionCardPlayModal
          key={`${playing.tab}-${playing.id}`}
          kind={playing.tab === "notes" ? "note" : "card"}
          cardId={playing.id}
          cardName={playing.name}
          playerId={playing.playerId}
          seq={playing.seq}
          over={formOver}
          onClose={closeForm}
          onPlayed={closeForm}
        />
      )}
      {using && (
        <FactionComponentUseModal
          kind={using.kind}
          componentId={using.component_id}
          name={using.name}
          playerId={using.player_id}
          over={formOver}
          onClose={closeForm}
          onDone={() => {
            closeForm();
            void refetch();
          }}
        />
      )}
    </>
  );
}

/**
 * Zdolność ze stałym oknem (cała faza, np. Carth of Golden Sands - także w cudzej turze): jedna
 * cicha linia „Ready” w centrum decyzji zamiast pełnej karty. Tekst po kliknięciu nazwy, ukrycie
 * (X) obowiązuje, dopóki zdolność nie zniknie (wyczerpanie, koniec fazy). Pełna szerokość kolumny
 * i stały kształt (rozwinięcie dokleja tekst pod wierszem); uchwytem jest pasek centrum, a także
 * sam wiersz (przyciski mają ``data-no-drag``).
 */
function StandingChip({
  row,
  owner,
  onUse,
  onHide,
  onDragStart,
  onDragReset,
}: {
  row: AvailableNow;
  owner: ReactNode;
  onUse: () => void;
  onHide: () => void;
  onDragStart: (event: ReactPointerEvent) => void;
  onDragReset: () => void;
}) {
  const [open, setOpen] = useState(false);
  return (
    <section className={styles.chip} data-standing aria-label={`Ready to use: ${row.name}`}>
      <div
        className={styles.chipRow}
        onPointerDown={onDragStart}
        onDoubleClick={onDragReset}
        title="Drag to move · double-click resets position"
      >
        <button
          type="button"
          data-no-drag
          className={styles.chipName}
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          title={open ? "Hide card text" : "Show card text"}
        >
          <span className={styles.chipLabel}>
            <span className={styles.chipMeta}>
              <small className={styles.kind}>Ready · {KIND_LABEL[row.kind]}</small>
              {owner}
            </span>
            <b>{row.name}</b>
          </span>
          {open ? <IconChevronUp size={12} aria-hidden="true" /> : <IconChevronDown size={12} aria-hidden="true" />}
        </button>
        <button type="button" data-no-drag className={buttonClass("default", "xs")} onClick={onUse}>
          Use
        </button>
        <button
          type="button"
          data-no-drag
          className={styles.iconBtn}
          aria-label={`Hide: ${row.name}`}
          title="Hide until this ability is no longer available"
          onClick={onHide}
        >
          <IconX size={13} aria-hidden="true" />
        </button>
      </div>
      {open && <p className={styles.text}>{row.text}</p>}
    </section>
  );
}

export default DecisionCenter;
