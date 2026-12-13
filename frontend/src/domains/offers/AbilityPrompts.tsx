import { useEffect, useMemo, useState, type PointerEvent as ReactPointerEvent, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { IconBolt, IconChevronDown, IconChevronUp, IconX } from "@tabler/icons-react";
import { DecisionFrame } from "@/shared/ui/DecisionFrame";
import { fetchJson } from "@/api/fetchJson";
import { useActivityFeed } from "@/api/useBoardEditor";
import { useGameState } from "@/api/useGameState";
import { useOpenWindows } from "@/api/useOpenWindows";
import type { FactionComponentKind } from "@/api/useFactionComponents";
import { DEFAULT_GAME_ID } from "@/config";
import { FactionComponentUseModal } from "@/domains/game-shell/components/TurnControls/FactionComponentUseModal";
import { ActionCardPlayModal } from "@/domains/game-shell/components/TurnControls/ActionCardPlayModal";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { HandReactionRows, type HandPlay } from "./HandReactionPrompts";
import { DecisionColumn } from "./DecisionColumn";
import { TransactionOfferPrompt } from "./TransactionOfferPrompt";
import { humanHandOwners } from "./handReactions";
import { OfferCard, useDecisionOffers } from "./OffersModal";
import { isResearchOffer } from "./ResearchOfferOverlay";
import { useDraggablePanel } from "@/hooks/useDraggablePanel";
import { DraggablePill } from "@/shared/ui/DraggablePill";
import { useAfterDice } from "@/domains/dice/diceGate";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { PHASE_WINDOW_SELECTOR, useDomPresence } from "@/hooks/useDecisionZone";
import { useBattleDecisionSlot } from "@/domains/battle/battleDecisionSlot";
import { useDeskPlayer } from "@/domains/game-shell/components/TurnControls/useDeskPlayer";
import {
  bannerCoversPlayer,
  type ReactionComponent,
} from "@/domains/game-shell/components/BottomHandDock/reactionPlayables";
import { buttonClass } from "@/ds";
import styles from "./AbilityPrompts.module.css";

/*
 * „Available now” (RULES.md 62.0): zdolności typu „During X: you may…” (bohater Sardakk po ruchu,
 * G'hom Sek'kus przy lądowaniu, Munitions Reserves po rzucie, Doctor Sucaban przy badaniu…) nie
 * są reakcją na zdarzenie, więc silnik nie tworzy dla nich oferty. Ta karta pokazuje je SAMA,
 * gdy tylko robią się użyteczne - gracz nie musi ich szukać w menu lidera.
 */

/**
 * One shared available-now row shape (T-0423 attempt 2): the reaction banners build their
 * "Use <component>" buttons from the same rows this center frames, so the type lives with
 * the banner helper (`reactionPlayables.ts`) instead of being duplicated here.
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
 * Odrzucone „Not now” wracają dopiero, gdy zdolność przestanie być dostępna i znów się pojawi
 * (nowe okno), zamiast wyskakiwać przy każdej zmianie stanu.
 */
export function pruneDismissed(dismissed: Set<string>, available: AvailableNow[]): Set<string> {
  const live = new Set(available.map(promptKey));
  const kept = [...dismissed].filter((key) => live.has(key));
  return kept.length === dismissed.size ? dismissed : new Set(kept);
}

/**
 * Rows the center actually shows: not dismissed, mine in a network game, and not already
 * named by an open reaction banner for that player (T-0423 attempt 2 — the banner's
 * "Use <component>" button and this frame/chip would prompt the same decision twice).
 * `hidesFor` decides per owner whether a banner covers them at this screen.
 */
export function visibleAvailableNow(
  rows: AvailableNow[],
  opts: {
    dismissed: Set<string>;
    mySeat: string | null;
    hidesFor: (playerId: string) => boolean;
  },
): AvailableNow[] {
  return rows.filter(
    (row) =>
      !opts.dismissed.has(promptKey(row)) &&
      (opts.mySeat === null || row.player_id === opts.mySeat) &&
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
 * wyglądzie, w jednej kolumnie (``DecisionColumn``): what blocks the game (offers, invites) on
 * top and expanded; optional prompts below as collapsed rows. Nothing pending = no column.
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
  const [dismissed, setDismissed] = useState<Set<string>>(new Set());
  const [using, setUsing] = useState<AvailableNow | null>(null);
  const [playing, setPlaying] = useState<HandPlay | null>(null);
  const [minimized, setMinimized] = useState(false);
  const drag = useDraggablePanel("decisionCenter.pos.v2");
  const { data: me } = useNetworkMe();
  // Gra sieciowa: widzę tylko decyzje MOJEGO miejsca (cudze okna nic mi nie dają).
  const mySeat = me?.network ? (me.player_id ?? "") : null;
  // Battle window open: the panel is docked in its centre column (never over a fleet).
  const battleSlot = useBattleDecisionSlot((s) => s.node);
  const inBattle = useBattleDecisionSlot((s) => s.handled);
  const offer = useDecisionOffers(mySeat, inBattle);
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
  useEffect(() => {
    setDismissed((cur) => pruneDismissed(cur, available));
  }, [available]);

  // The reaction banner exists only for the desk player (attempt 2): hide this center's
  // duplicate frame/chip only for that same viewer while the banner decides for them;
  // every other owner's rows keep showing here.
  const deskPlayerId = useDeskPlayer()?.discordId ?? null;
  const visible = visibleAvailableNow(available, {
    dismissed,
    mySeat,
    hidesFor: (playerId) => bannerCoversPlayer(gameState, deskPlayerId, playerId),
  });
  const moments = visible.filter((row) => !row.standing);
  const standing = visible.filter((row) => row.standing);
  const dismiss = (row: AvailableNow) => setDismissed((cur) => new Set(cur).add(promptKey(row)));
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

  // Jedna strefa decyzji (U3): przy otwartym oknie fazy (status, Rada, karta strategii) centrum
  // nie jest drugim oknem - czeka jako pastylka „+N”; klik pokazuje je na chwilę (`peek`), a po
  // zamknięciu okna fazy wraca samo.
  const phaseOpen = useDomPresence(PHASE_WINDOW_SELECTOR);
  const [peek, setPeek] = useState(false);
  useEffect(() => {
    if (!phaseOpen) setPeek(false);
  }, [phaseOpen]);
  const yielded = phaseOpen && !peek;
  const invites = (gameState?.transactionTables ?? []).filter(
    (t) => handOwners.includes(t.partner) || (t.prefilled && handOwners.includes(t.opener)),
  ).length;
  const waiting = waitingDecisions({
    offers: offer.first && !research ? 1 + offer.queued : 0,
    moments: moments.length,
    invites,
  });
  const docked = battleSlot !== null;
  const showPill = ((minimized && !docked) || (yielded && waiting > 0)) && !using && !playing;

  // A spectator watches only: no offer, invite or available-now row is actionable for them
  // (the server already sends none; this keeps the center from ever offering one).
  const spectator = useIsSpectator();
  if (spectator) return null;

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
          i ustępuje oknu fazy (czeka jako pastylka „+N”). Pusta kolumna nie rysuje się wcale. */}
      {!using && !playing && (docked || !minimized) && !yielded &&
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
            required={
              <>
                {/* The engine waits for this answer (mandatory or "may") - it blocks the game. */}
                {offer.first && !research && offerReady && (
                  <OfferCard offer={offer.first} queued={offer.queued} />
                )}
                <TransactionOfferPrompt
                  gameState={gameState}
                  handOwners={handOwners}
                  nameOf={playerName}
                />
              </>
            }
            optional={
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
                    icon={<IconBolt size={16} aria-hidden="true" />}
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
                    collapsible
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
            }
          />,
          battleSlot ?? document.body,
        )}
      {playing && (
        <ActionCardPlayModal
          key={`${playing.tab}-${playing.id}`}
          kind={playing.tab === "notes" ? "note" : "card"}
          cardId={playing.id}
          cardName={playing.name}
          playerId={playing.playerId}
          onClose={() => setPlaying(null)}
          onPlayed={() => setPlaying(null)}
        />
      )}
      {using && (
        <FactionComponentUseModal
          kind={using.kind}
          componentId={using.component_id}
          name={using.name}
          playerId={using.player_id}
          onClose={() => setUsing(null)}
          onDone={() => {
            setUsing(null);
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
        <IconBolt size={14} aria-hidden="true" className={styles.icon} />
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
