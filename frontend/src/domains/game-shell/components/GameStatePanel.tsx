import {
  useEffect,
  useState,
  type CSSProperties,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from "react";
import { useParams } from "react-router-dom";
import { Button, Collapse, Group, Stack, Text, UnstyledButton, buttonClass } from "@/ds";
import { AppModal } from "@/shared/ui/AppModal";
import {
  IconArrowsMove,
  IconBolt,
  IconChevronDown,
  IconClockHour4,
  IconGripVertical,
  IconLayoutGrid,
  IconSparkles,
  IconSwords,
  IconTarget,
  IconTrophy,
} from "@tabler/icons-react";
import { useDraggablePanel } from "@/hooks/useDraggablePanel";
import { PANEL_DRAG_TOOLTIP } from "@/shared/ui/panelDragTooltip";
import { useHudMetric } from "@/hooks/useHudMetric";
import cx from "clsx";
import { useGameState } from "@/api/useGameState";
import {
  useBoardEditor,
  useStrategyCards,
  type StrategyCardState,
} from "@/api/useBoardEditor";
import { useSettingsStore } from "@/state/appStore";
import { useGameData } from "@/state/useGameContext";
import { TacticalActionPanel } from "./TacticalActionWindow";
import { isTurnEndWindow, turnButtonBlockers, turnEndLabel } from "./TurnControls/expeditionButton";
import { DEFAULT_GAME_ID } from "@/config";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { resolvePrimaryRgb } from "@/entities/lookup/colors";
import type {
  GamePhase,
  GameState,
  GameStateCombat,
  PlayerData,
} from "@/entities/data/types";
import {
  loadStoredChoice,
  saveStoredChoice,
} from "@/utils/localStorageSettings";
import { isMobileDevice } from "@/utils/isTouchDevice";
import { SC_NAMES } from "@/entities/data/strategyCardColors";
import {
  prettifyId,
  resolveSystemName,
} from "./GameEventPanel/eventFormatting";
import { CoachSection } from "@/domains/tutorial";
import { FoldTab } from "@/domains/navigation/FoldTab";
import { useCrowdedOut } from "@/domains/navigation/hudRoom";
import { jumpToArea, jumpToSeatOnBoard } from "@/domains/navigation/tableNav";
import { useStepAside } from "@/domains/navigation/useTableView";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { controlsAllSeats, useDecisionOffers } from "@/domains/offers/OffersModal";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { AgendaRow } from "./GameStateAgenda";
import { StrategyCardPicker } from "@/shared/ui/StrategyCardPicker";
import { getPlayerDisplayName, playerNameForColor } from "./gameStatePlayers";
import { SC_TONE } from "@/shared/ui/scTone";
import hud from "@/shared/ui/hudChrome.module.css";
import styles from "./GameStatePanel.module.css";

export type PhaseStep = "strategy" | "action" | "status" | "agenda";

type PhaseConfig = {
  label: string;
  /** Signal triplet (space-separated) the plate's top line and dot key to. */
  tone: string;
  step: PhaseStep | null;
};

const TONE = {
  neutral: "var(--ds-hair-rgb)",
  strategy: "var(--ds-sig-break)",
  action: "var(--ds-sig-bio)",
  status: "var(--ds-sig-warn)",
  agenda: "var(--ds-sig-law)",
  combat: "var(--ds-sig-danger)",
  finished: "var(--ds-sig-relic)",
};

const PHASE_CONFIGS: Record<GamePhase, PhaseConfig> = {
  unknown: { label: "Unknown phase", tone: TONE.neutral, step: null },
  "setup.draft": { label: "Setup · Draft", tone: TONE.neutral, step: null },
  "setup.players": { label: "Setup · Players", tone: TONE.neutral, step: null },
  strategy: { label: "Strategy phase", tone: TONE.strategy, step: "strategy" },
  action: { label: "Action phase", tone: TONE.action, step: "action" },
  "status.scoring": {
    label: "Status · Scoring",
    tone: TONE.status,
    step: "status",
  },
  "status.homework": {
    label: "Status · Homework",
    tone: TONE.status,
    step: "status",
  },
  "agenda.readyToFlip": {
    label: "Agenda · Ready",
    tone: TONE.agenda,
    step: "agenda",
  },
  "agenda.whens": {
    label: "Agenda · Whens",
    tone: TONE.agenda,
    step: "agenda",
  },
  "agenda.afters": {
    label: "Agenda · Afters",
    tone: TONE.agenda,
    step: "agenda",
  },
  "agenda.voting": {
    label: "Agenda · Voting",
    tone: TONE.agenda,
    step: "agenda",
  },
  "agenda.resolving": {
    label: "Agenda · Resolving",
    tone: TONE.agenda,
    step: "agenda",
  },
  finished: { label: "Game over", tone: TONE.finished, step: null },
};

export const PHASE_STEPS: { step: PhaseStep; label: string }[] = [
  { step: "strategy", label: "Strategy" },
  { step: "action", label: "Action" },
  { step: "status", label: "Status" },
  { step: "agenda", label: "Agenda" },
];

/** The round phase a game phase belongs to (null outside the four phases). */
export function phaseToStep(phase: GamePhase): PhaseStep | null {
  return PHASE_CONFIGS[phase]?.step ?? null;
}

type SeatStatus = "acting" | "passed" | "waiting" | "picked" | "picking";

type Seat = {
  player: PlayerData;
  name: string;
  initiative: number | null;
  status: SeatStatus;
};

/** The player's colour as a comma triplet, for rgba(var(--pc), a). */
function playerTone(color: string | null | undefined): string | undefined {
  if (!color) return undefined;
  const rgb = resolvePrimaryRgb(color);
  return rgb ? `${rgb.red}, ${rgb.green}, ${rgb.blue}` : undefined;
}

function toneStyle(vars: Record<string, string | undefined>): CSSProperties {
  const entries = Object.entries(vars).filter(([, v]) => v !== undefined);
  return Object.fromEntries(entries) as CSSProperties;
}

function lowestInitiative(player: PlayerData): number | null {
  if (!player.scs?.length) return null;
  return Math.min(...player.scs);
}

function seatStatus(player: PlayerData, phase: GamePhase): SeatStatus {
  if (player.active) return phase === "strategy" ? "picking" : "acting";
  if (phase === "strategy") return player.scs?.length ? "picked" : "waiting";
  return player.passed ? "passed" : "waiting";
}

/**
 * Kolejność miejsc (speaker order) jako lista kolorów, rotowana tak, by zaczynać
 * od mówcy. Używana w fazie strategii — wybór idzie zegarowo od mówcy (RULES.md 24).
 * Gdy backend nie podał seatingOrder, zwraca pustą listę (fallback na inicjatywę).
 */
function speakerOrderColors(gameState: GameState): string[] {
  const order = gameState.seatingOrder ?? [];
  const speaker = gameState.speaker ?? null;
  if (order.length === 0) return [];
  if (!speaker || !order.includes(speaker)) return order;
  const idx = order.indexOf(speaker);
  return [...order.slice(idx), ...order.slice(0, idx)];
}

function isSeated(player: PlayerData): boolean {
  if (!player.faction || player.faction === "neutral") return false;
  const name = getPlayerDisplayName(player, player.color).toLowerCase();
  return !name.endsWith(".deck") && !name.endsWith('.deck"');
}

/**
 * Miejsca graczy w kolejności zależnej od fazy:
 * - faza strategii: SPEAKER ORDER (mówca pierwszy, zegarowo) — tak idzie wybór kart;
 * - pozostałe fazy: INICJATYWA kart (najniższy numer pierwszy).
 * Gdy brak speaker order (``seatColors`` puste), wszędzie używamy inicjatywy.
 */
function buildSeats(
  playerData: PlayerData[],
  phase: GamePhase,
  seatColors: string[],
): Seat[] {
  const seats = playerData.filter(isSeated).map((player) => ({
    player,
    name: getPlayerDisplayName(player, player.color),
    initiative: lowestInitiative(player),
    status: seatStatus(player, phase),
  }));

  if (phase === "strategy" && seatColors.length > 0) {
    const rank = new Map(seatColors.map((color, i) => [color, i]));
    return seats.sort(
      (a, b) =>
        (rank.get(a.player.color ?? "") ?? 99) -
        (rank.get(b.player.color ?? "") ?? 99),
    );
  }
  return seats.sort((a, b) => (a.initiative ?? 99) - (b.initiative ?? 99));
}

function systemLabel(
  position: string | null,
  tiles: Record<string, { systemId: string }> | undefined,
): string | null {
  if (!position) return null;
  const systemId = tiles?.[position]?.systemId;
  const name = systemId
    ? resolveSystemName(position, { [position]: systemId })
    : position;
  return name === position ? position : `${position} ${name}`;
}

function nowPhrase(phase: GamePhase, system: string | null): string {
  if (phase === "action") {
    return system ? `Tactical action · ${system}` : "Taking a turn";
  }
  if (phase === "strategy") return "Picking a strategy card";
  if (phase === "agenda.voting") return "Casting votes";
  if (phase.startsWith("agenda")) return "Agenda phase";
  if (phase.startsWith("status")) return "Status phase";
  return "On the clock";
}

const PANEL_OPEN_KEY = "ti4_game_state_panel_open";

/**
 * Whether the plate is expanded, remembered across games and reloads. The
 * plate floats over the board's top-left corner, so leaving it open is the
 * player's choice; a phone starts collapsed.
 */
function useGameStatePanelOpen(): [boolean, (next: boolean) => void] {
  const [isOpen, setIsOpen] = useState(() => {
    const stored = loadStoredChoice(PANEL_OPEN_KEY, ["true", "false"]);
    if (stored === null) return !isMobileDevice();
    return stored === "true";
  });

  const set = (next: boolean) => {
    setIsOpen(next);
    saveStoredChoice(PANEL_OPEN_KEY, String(next), "game state panel state");
  };

  return [isOpen, set];
}

const DETAILS_ID = "game-state-panel-details";

export function PlateHeader({
  label,
  meta,
  metaTitle,
  isOpen,
  onToggle,
  onHandlePointerDown,
  onResetPosition,
}: {
  label: string;
  meta: ReactNode;
  /** Full text of the (possibly ellipsised) meta, shown on hover - the collapsed plate's player name (PT-10). */
  metaTitle?: string;
  isOpen: boolean;
  onToggle: () => void;
  onHandlePointerDown: (event: ReactPointerEvent) => void;
  onResetPosition: () => void;
}) {
  const action = isOpen ? "Collapse game state" : "Expand game state";
  return (
    // Nagłówek = uchwyt przeciągania panelu (pointer-down zaczyna drag). Klik w
    // przycisk zwijania [data-no-drag] nie rusza panelu. Dwuklik = reset pozycji.
    <div
      className={cx(hud.plateHead, styles.header)}
      onPointerDown={onHandlePointerDown}
      onDoubleClick={onResetPosition}
      title={PANEL_DRAG_TOOLTIP}
    >
      <span className={styles.dragGrip} aria-hidden="true">
        <IconGripVertical size={13} />
      </span>
      <span className={styles.phaseDot} aria-hidden="true" />
      <span className={cx(hud.plateTitle, styles.phaseLabel)}>{label}</span>
      <span className={styles.headerMeta} title={metaTitle}>
        {meta}
      </span>
      <UnstyledButton
        data-no-drag
        className={styles.collapseBtn}
        aria-controls={DETAILS_ID}
        aria-expanded={isOpen}
        aria-label={action}
        title={action}
        onClick={onToggle}
      >
        <IconChevronDown
          aria-hidden="true"
          size={13}
          className={cx(styles.chevron, isOpen && styles.chevronOpen)}
        />
      </UnstyledButton>
    </div>
  );
}

function PhaseTrack({ phase }: { phase: GamePhase }) {
  const step = phaseToStep(phase);
  if (!step) return null;
  const current = PHASE_STEPS.findIndex((s) => s.step === step);
  return (
    <div className={styles.track} aria-label="Phase">
      {PHASE_STEPS.map((s, index) => {
        const state =
          index < current ? "done" : index === current ? "now" : undefined;
        return (
          <span
            key={s.step}
            className={styles.trackStep}
            data-s={state}
            aria-current={state === "now" ? "step" : undefined}
          >
            {s.label}
          </span>
        );
      })}
    </div>
  );
}

function FactionMark({
  player,
  size,
}: {
  player: PlayerData | undefined;
  size: number;
}) {
  if (!player?.faction) return <span style={{ width: size, height: size }} />;
  return (
    <CircularFactionIcon
      faction={player.faction}
      size={size}
      factionImageOverride={player.factionImage}
      factionImageTypeOverride={player.factionImageType}
    />
  );
}

function NowCallout({
  player,
  name,
  detail,
  icon,
}: {
  player: PlayerData | undefined;
  name: string;
  detail: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div
      className={styles.now}
      style={toneStyle({ "--pc": playerTone(player?.color) })}
    >
      {icon ?? <FactionMark player={player} size={26} />}
      <span className={styles.nowText}>
        <b className={styles.nowName}>{name}</b>
        <small className={styles.nowDetail}>{detail}</small>
      </span>
    </div>
  );
}

function ScDisc({ initiative }: { initiative: number | null }) {
  if (initiative === null) {
    return <span className={cx(styles.disc, styles.discEmpty)}>–</span>;
  }
  return (
    <span
      className={styles.disc}
      style={toneStyle({ "--scc": SC_TONE[initiative] })}
    >
      {initiative}
    </span>
  );
}

/** Etykiety statusu miejsca po polsku (planszówkowy, czytelny ton). */
const SEAT_STATUS_LABEL: Record<SeatStatus, string> = {
  acting: "Active",
  picking: "Picking",
  passed: "passed",
  picked: "picked",
  waiting: "Waiting",
};

function TurnOrder({
  seats,
  activeColor,
  phase,
  jumps,
}: {
  seats: Seat[];
  activeColor: string | null;
  phase: GamePhase;
  /** On the map a row leads to the player's area; in the Player tab there is nowhere to go. */
  jumps: boolean;
}) {
  if (seats.length === 0) return null;
  const orderLabel =
    phase === "strategy" ? "Pick order (from Speaker)" : "Turn order (initiative)";
  return (
    <div className={styles.section}>
      <span className={styles.label}>{orderLabel}</span>
      <div className={styles.order} role="list" aria-label={orderLabel}>
        {seats.map((seat) => {
          const isActive = seat.player.color === activeColor;
          const row = (
            <>
              <ScDisc initiative={seat.initiative} />
              <FactionMark player={seat.player} size={18} />
              <span className={styles.seatName}>{seat.name}</span>
              <span className={styles.seatStatus}>
                {SEAT_STATUS_LABEL[seat.status]}
              </span>
            </>
          );
          const look = {
            className: styles.seat,
            "data-s": seat.status,
            "data-active": isActive || undefined,
            style: toneStyle({ "--pc": playerTone(seat.player.color) }),
          };
          return (
            <div key={seat.player.color} role="listitem">
              {jumps ? (
                <button
                  type="button"
                  {...look}
                  title={`Go to ${seat.name}'s player area (Shift: their field on the board)`}
                  onClick={(event) =>
                    event.shiftKey
                      ? jumpToSeatOnBoard(seat.player.faction)
                      : jumpToArea(seat.player.faction)
                  }
                >
                  {row}
                </button>
              ) : (
                <div {...look}>{row}</div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

/**
 * Strategy cards still being followed: who has yet to resolve the secondary
 * of each played card.
 */
function FollowQueue({ seats }: { seats: Seat[] }) {
  const pending = new Map<number, Seat[]>();
  for (const seat of seats) {
    for (const sc of seat.player.unfollowedSCs ?? []) {
      pending.set(sc, [...(pending.get(sc) ?? []), seat]);
    }
  }
  if (pending.size === 0) return null;

  return (
    <>
      {[...pending.entries()].map(([sc, waiting]) => (
        <div key={sc} className={styles.follow}>
          <span className={styles.label}>
            Following {sc}
            {SC_NAMES[sc] ? ` · ${prettifyId(SC_NAMES[sc].toLowerCase())}` : ""}
          </span>
          <span className={styles.followChips}>
            {waiting.map((seat) => (
              <span key={seat.player.color} title={seat.name}>
                <FactionMark player={seat.player} size={16} />
              </span>
            ))}
          </span>
          <span className={styles.followCount}>{waiting.length} left</span>
        </div>
      ))}
    </>
  );
}

function CombatSection({
  combat,
  playerData,
  location,
}: {
  combat: GameStateCombat;
  playerData: PlayerData[];
  location: string | null;
}) {
  const sides = combat.participantColors;
  return (
    <div className={styles.section}>
      <span className={styles.label}>
        <IconSwords size={11} aria-hidden="true" />
        Combat{location ? ` · ${location}` : ""}
        {combat.unitHolder ? ` · ${combat.unitHolder}` : ""}
        {combat.round !== null ? ` · round ${combat.round}` : ""}
      </span>
      {sides.length > 0 && (
        <div className={styles.sides}>
          {sides.map((color, index) => {
            const player = playerData.find((p) => p.color === color);
            return (
              <span
                key={color}
                className={styles.side}
                data-align={index === 0 ? "start" : "end"}
                style={toneStyle({ "--pc": playerTone(color) })}
              >
                <FactionMark player={player} size={18} />
                <span>{playerNameForColor(playerData, color)}</span>
              </span>
            );
          })}
        </div>
      )}
    </div>
  );
}

function WinnerCallout({
  winner,
  playerData,
}: {
  winner: string;
  playerData: PlayerData[];
}) {
  const player = playerData.find((p) => p.color === winner);
  return (
    <NowCallout
      player={player}
      name={`${playerNameForColor(playerData, winner)} wins`}
      detail="Victory points reached"
      icon={
        <span className={styles.trophy}>
          <IconTrophy size={16} aria-hidden="true" />
        </span>
      }
    />
  );
}

type Locations = { system: string | null; combat: string | null };

/**
 * Active galactic event (`R_status_phase` notes/1.2): the one event in play applies to EVERY
 * player, so the panel names it regardless of whose turn or phase it is. The state carries the
 * card's catalog alias - the readable name comes from it (`prettifyId`), never from a card list
 * duplicated in the frontend.
 */
export function GalacticEventChip({ event }: { event: string }) {
  const name = prettifyId(event);
  return (
    <div className={styles.section}>
      <span
        className={styles.eventChip}
        role="note"
        aria-label={`Active galactic event: ${name}`}
        title="Its rules apply to every player while the event is in play"
      >
        <IconSparkles size={12} aria-hidden="true" />
        <span className={styles.label}>Galactic event</span>
        <b>{name}</b>
      </span>
    </div>
  );
}

/**
 * Tryb renderowania wnętrza panelu stanu:
 * - ``"info"`` — pływający panel „Game state": TYLKO warstwa informacyjna (kto gra,
 *   faza, kolejka, pomoc przy wyborze kart jako PODGLĄD). Zero klikalnych akcji —
 *   przeniesione w inne miejsca (faza akcji, sterowanie turą/rundą).
 * - ``"full"`` — kontrolki akcji (zakładka gracza): pełny zestaw z przyciskami
 *   (okno czasowe, wybór/zagranie kart, faza akcji, End turn/Pass/Next phase).
 *
 * Żaden komponent nie jest usuwany — w trybie ``info`` renderujemy jego
 * informacyjny wariant, a klikalne elementy pomijamy.
 */
type PanelVariant = "info" | "full";

function PlateBody({
  gameState,
  playerData,
  locations,
  variant = "full",
}: {
  gameState: GameState;
  playerData: PlayerData[];
  locations: Locations;
  variant?: PanelVariant;
}) {
  const { phase, activePlayer, winner, activeCombat } = gameState;
  if (phase === "finished" && winner) {
    return <WinnerCallout winner={winner} playerData={playerData} />;
  }

  const isInfo = variant === "info";
  const seatColors = speakerOrderColors(gameState);
  const seats = buildSeats(playerData, phase, seatColors);
  // Gracz, którego jest TURA: preferujemy ``activeTurnPlayer`` (nie gaśnie przy
  // passed), spadając na ``activePlayer`` (highlight). Dzięki temu po pasie panel
  // wciąż wie, czyja tura — End turn/Pass i status karty nie znikają (RULES.md 31.4).
  const turnColor = gameState.activeTurnPlayer ?? activePlayer;
  const active = playerData.find((p) => p.color === turnColor);
  const isAgenda = phase.startsWith("agenda");
  // Pływający panel fazy (info) jest ZWIĘZŁY (decyzja użytkownika): w fazie strategii
  // kolejność wyboru i karty pokazuje stół kart strategii na środku ekranu
  // (StrategyCardTable), więc panel ich nie dubluje. Pełny wariant (zakładka) bez zmian.
  const showOrder = phase === "action" || (phase === "strategy" && !isInfo);

  // Status karty strategii aktywnego gracza (faza akcji): czy ma kartę i czy
  // już ją zagrał. Steruje bramką przycisku „Pass" (nie można pasować przed
  // akcją strategiczną — RULES.md 31.2 / R_action_phase) i banerem statusu.
  const strategyStatus = usePlayerStrategyStatus(active);

  return (
    <>
      {/* Odrzucone akcje (422) pokazuje teraz PANEL KOMUNIKATÓW u góry ekranu
          (PhaseNoticePanel) — jedno, spójne miejsce. Dawny lokalny NoticeBanner
          usunięty, by nie dublować komunikatu (DECYZJA 2026-11). */}
      {gameState.pendingWindow && (
        <WindowSection
          window={gameState.pendingWindow}
          playerData={playerData}
          variant={variant}
        />
      )}
      {gameState.galacticEvent && (
        <GalacticEventChip event={gameState.galacticEvent} />
      )}
      {activePlayer && (
        <NowCallout
          player={active}
          name={playerNameForColor(playerData, activePlayer)}
          detail={nowPhrase(phase, locations.system)}
        />
      )}
      {activeCombat && (
        <CombatSection
          combat={activeCombat}
          playerData={playerData}
          location={locations.combat}
        />
      )}
      {showOrder && (
        <TurnOrder
          seats={seats}
          activeColor={activePlayer}
          phase={phase}
          jumps={isInfo && !isMobileDevice()}
        />
      )}
      {/* Strategy phase: the same picker component as the card table over the
          map, so both offer the Checks & Balances recipient and the labelled
          Speaker chips. */}
      {phase === "strategy" && !isInfo && (
        <div className={styles.section}>
          <StrategyCardPicker layout="panel" />
        </div>
      )}
      {/* Faza akcji = same klikalne akcje → tylko w trybie pełnym (osobne miejsce). */}
      {phase === "action" && !isInfo && (
        <>
          {/* Wyraźny status karty strategii aktywnego gracza: jaką kartę ma i
              czy ją zagrał. Odpowiada na „chcę widzieć jaką kartę wybrałem". */}
          <StrategyCardStatus player={active} status={strategyStatus} />
          <ActionPhasePanel
            seats={seats}
            activeSystem={gameState.activeSystem}
            tacticalStep={gameState.tacticalStep ?? null}
            systemLabel={locations.system}
            activePlayerColor={gameState.activePlayer}
          />
        </>
      )}
      {isAgenda && (
        <AgendaRow
          agenda={gameState.agenda}
          phase={phase}
          activePlayer={activePlayer}
          playerData={playerData}
        />
      )}
      {/* Sterowanie turą/fazą/rundą = klikalne akcje → tylko w trybie pełnym. */}
      {!isInfo && (
        <PhaseControls
          gameState={gameState}
          activePlayer={active}
          canPass={strategyStatus.canPass}
          passBlockReason={strategyStatus.passBlockReason}
        />
      )}
    </>
  );
}

/** Czytelne etykiety typów okien czasowych (RULES.md 29.2). */
const WINDOW_LABELS: Record<string, string> = {
  STRATEGY_SECONDARY: "Strategy Card secondary",
  COMBAT_ASSIGN_HITS: "Assign hits in combat",
  COMBAT_RETREAT: "Announce retreats",
  CAPACITY: "Capacity exceeded",
  FLEET_POOL: "Fleet pool exceeded",
  SPACE_CANNON: "Space Cannon",
  REACTION: "Reaction window",
};

/*
 * Okna rozstrzygane WŁASNYM oknem/panelem (walka, Space Cannon, pojemność, pula floty,
 * oferty): ogólnej odpowiedzi w oknie nie ma (backend jej nie przyjmuje — omijała obowiązkowe
 * decyzje). Panel pokazuje, GDZIE rozstrzygnąć okno; God-Mode dostaje wentyl „Close window”.
 */
const WINDOW_RESOLVED_ELSEWHERE: Record<string, string> = {
  COMBAT_ASSIGN_HITS: "Assign the hits in the battle window.",
  COMBAT_RETREAT: "Announce the retreat in the battle window.",
  CAPACITY: "Remove the excess units in the capacity window.",
  FLEET_POOL: "Return the excess ships in the fleet pool window.",
  SPACE_CANNON: "Fire or pass in the Space Cannon step panel.",
  REACTION: "Decide on the pending offers in the offers window.",
};

/**
 * Panel otwartego OKNA CZASOWEGO (timing window, Etap E8). Pokazuje wyraźnie, czyja
 * teraz reakcja (kolejka graczy pytanych po kolei — RULES.md 29.2) i daje przyciski
 * odpowiedzi. ``currentResponder`` to KOLOR gracza (jak ``activePlayer``), więc
 * dopasowujemy go do ``playerData`` po kolorze; odpowiedź adresujemy stabilnym
 * ``currentResponderId`` (player_id). W T2 decyzje to „Wykonaj"/„Pas" (etykiety) —
 * efekty konkretnych okien (secondary zużywa żeton, assign-hits usuwa jednostki)
 * dojdą od T3.
 */
export function WindowSection({
  window,
  playerData,
  variant = "full",
}: {
  window: NonNullable<GameState["pendingWindow"]>;
  playerData: PlayerData[];
  variant?: PanelVariant;
}) {
  const { strategySecondary, closeWindow } = useBoardEditor();
  const [busy, setBusy] = useState(false);
  // Offers the viewer can act on, through the one selector `AbilityPrompts` uses
  // (my seat in a network game, every offer in local play). The REACTION line below
  // points at the offers window only when that selector returns an offer for the
  // viewer - otherwise the panel says who the game is waiting for (T-0502).
  const { data: me } = useNetworkMe();
  // Network: my seat only (a seatless spectator gets no offers, T-0514); local/solo and
  // host test mode (network host without a seat, T-0707) pass the shared `showAll` rule.
  const mySeat = me?.network ? (me.player_id ?? "") : null;
  // Conservative while `/network/me` loads: `showAll` only once we KNOW the viewer's role
  // (T-0514 attempt 2).
  const hasOwnOffer =
    (({ first, landing }) => first !== null || landing)(
      useDecisionOffers(mySeat, [], { showAll: controlsAllSeats(me) }),
    );
  // God-Mode (Settings → Testing): odsłania wentyl „Close window" dla okien,
  // które mają własny panel rozstrzygania.
  const godMode = useSettingsStore((s) => s.settings.skipPhases);

  const isInfo = variant === "info";
  const label = WINDOW_LABELS[window.windowType] ?? window.windowType;
  const elsewhere = WINDOW_RESOLVED_ELSEWHERE[window.windowType] ?? null;
  // REACTION (T-0502): "Decide on the pending offers…" only when the viewer really
  // has an offer to decide; otherwise name the current responder we are waiting
  // for (the "Waiting for…" wording of TurnStatusChip).
  const responderById = playerData.find((p) => p.discordId === window.currentResponderId);
  const waitingName = window.currentResponder
    ? playerNameForColor(playerData, window.currentResponder)
    : responderById
      ? getPlayerDisplayName(responderById, window.currentResponderId ?? "")
      : window.currentResponderId;
  const reactionLine =
    window.windowType === "REACTION" && !hasOwnOffer && waitingName
      ? `Waiting for ${waitingName}.`
      : elsewhere;
  // Przyciski odpowiedzi tylko dla secondary karty strategii (jedyne okno rozstrzygane w tym
  // panelu); okno nieznanego typu pokazuje tylko stan kolejki.
  const isSecondary = window.windowType === "STRATEGY_SECONDARY";
  const showGenericControls = !isInfo && isSecondary;
  const showCloseVent = !isInfo && (elsewhere == null || godMode);

  const run = async (fn: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    try {
      await fn();
    } finally {
      setBusy(false);
    }
  };

  // Secondary karty strategii: własny endpoint (efekt + przesunięcie kolejki, RULES.md 31.6).
  const respond = (execute: boolean) => {
    const id = window.currentResponderId;
    if (id) void run(() => strategySecondary(id, execute));
  };

  return (
    <div className={styles.section}>
      <span className={styles.label}>{label}</span>
      {window.isComplete || !window.currentResponderId ? (
        <>
          <span className={styles.label}>
            {isInfo
              ? "Everyone has responded"
              : "Everyone has responded — close the window"}
          </span>
          {/* Zamknięcie okna = klikalna akcja → tylko w trybie pełnym. Okna z własnym
              panelem zamykają się same po rozstrzygnięciu; ręczny wentyl tylko w God-Mode. */}
          {showCloseVent && (
            <div className={styles.controls}>
              <button
                type="button"
                className={styles.scPickBtn}
                disabled={busy}
                onClick={() => void run(() => closeWindow())}
              >
                Close window
              </button>
            </div>
          )}
        </>
      ) : (
        <>
          {/* Respondent (U4): kto decyduje — tylko w ramie okna decyzji; tu sama kolejka. */}
          <span className={styles.label}>
            Remaining in queue: {window.remaining}
          </span>
          {/* Okno z własnym panelem: tu tylko wskazówka, gdzie je rozstrzygnąć. */}
          {reactionLine && !godMode && (
            <span className={styles.label} role="status">{reactionLine}</span>
          )}
          {/* Odpowiedź w oknie = klikalne akcje → tylko w trybie pełnym (i tylko dla okien
              bez własnego panelu, chyba że God-Mode). */}
          {showGenericControls && (
            <div className={styles.controls}>
              <button
                type="button"
                className={styles.scPickBtn}
                disabled={busy}
                onClick={() => respond(true)}
                title="Follow — resolve the secondary ability"
              >
                Follow
              </button>
              <button
                type="button"
                className={styles.scPickBtn}
                disabled={busy}
                onClick={() => respond(false)}
                title="Decline the secondary"
              >
                Don't follow
              </button>
            </div>
          )}
          {/* God-Mode: wentyl hosta dla okna z własnym panelem (omija decyzję). */}
          {elsewhere && godMode && !isInfo && (
            <div className={styles.controls}>
              <button
                type="button"
                className={styles.scPickBtn}
                disabled={busy}
                onClick={() => void run(() => closeWindow())}
                title="God Mode: close this window without resolving it"
              >
                Close window
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}

/**
 * Status karty strategii aktywnego gracza w fazie akcji: które karty ma (numery
 * inicjatywy + nazwy), czy zagrał już przynajmniej jedną (``exhausted``) oraz czy
 * wolno mu spasować. Reguła: nie można spasować przed wykonaniem akcji
 * strategicznej (RULES.md 31.2 / R_action_phase) — tę bramkę egzekwuje backend
 * (422), a tu odwzorowujemy ją proaktywnie, by gracz dostał natychmiastowy sygnał
 * zamiast baneru błędu. Gdy gracz nie ma karty strategii (stan brzegowy), pas jest
 * dozwolony. Hook, bo czyta pulę kart strategii (``useStrategyCards``).
 */
type PlayerStrategyStatus = {
  cards: StrategyCardState[];
  hasCard: boolean;
  played: boolean;
  canPass: boolean;
  passBlockReason: string | null;
};

function usePlayerStrategyStatus(
  player: PlayerData | undefined,
): PlayerStrategyStatus {
  const { data: cards } = useStrategyCards();
  const mine = (cards ?? []).filter((c) => c.picked_by === player?.discordId);
  const hasCard = mine.length > 0;
  // Zagrana = którakolwiek karta gracza jest wyczerpana (zagrano primary).
  const played = mine.some((c) => c.exhausted);
  // Pas dozwolony, gdy gracz nie ma karty (brzegowo) albo już zagrał.
  const canPass = !hasCard || played;
  const passBlockReason = canPass
    ? null
    : "Play your Strategy Card before passing.";
  return { cards: mine, hasCard, played, canPass, passBlockReason };
}

/**
 * Baner statusu karty strategii aktywnego gracza (faza akcji). Pokazuje WYRAŹNIE,
 * jaką kartę gracz wybrał w fazie strategii i czy już ją zagrał w tej turze —
 * z odznaką stanu (dysk inicjatywy w barwie karty + „Played"/„Not played yet").
 * To czysty wskaźnik; zagranie karty dzieje się w zakładce „Strategic" niżej.
 */
function StrategyCardStatus({
  player,
  status,
}: {
  player: PlayerData | undefined;
  status: PlayerStrategyStatus;
}) {
  if (!player || !status.hasCard) return null;
  return (
    <div className={styles.scStatus}>
      <span className={styles.label}>
        <IconBolt size={11} aria-hidden="true" />
        Your Strategy Card
      </span>
      <div className={styles.scStatusCards}>
        {status.cards.map((card) => (
          <div
            key={card.initiative}
            className={styles.scStatusCard}
            data-played={card.exhausted || undefined}
          >
            <span
              className={styles.disc}
              style={toneStyle({ "--scc": SC_TONE[card.initiative] })}
            >
              {card.initiative}
            </span>
            <span className={styles.scStatusName}>{card.name}</span>
            <span
              className={styles.scStatusBadge}
              data-played={card.exhausted || undefined}
            >
              {card.exhausted ? "Played" : "Not played"}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

/** Trzy rodzaje akcji w fazie akcji TI4 (RULES.md 19). */
type ActionKind = "tactical" | "strategy" | "component";

const ACTION_KINDS: {
  kind: ActionKind;
  label: string;
  hint: string;
  icon: ReactNode;
}[] = [
  {
    kind: "tactical",
    label: "Tactical",
    hint: "Activate a system: movement, combat, invasion, production.",
    icon: <IconTarget size={15} aria-hidden="true" />,
  },
  {
    kind: "strategy",
    label: "Strategic",
    hint: "Resolve a Strategy Card (other players' secondary abilities).",
    icon: <IconBolt size={15} aria-hidden="true" />,
  },
  {
    kind: "component",
    label: "Component",
    hint: "Play an Action Card, or use a leader, technology or relic.",
    icon: <IconLayoutGrid size={15} aria-hidden="true" />,
  },
];

/**
 * Panel fazy akcji: planszówkowy wybór RODZAJU akcji (taktyczna / strategiczna /
 * komponentowa — trzy jedyne opcje w turze TI4), a pod spodem szczegóły wybranego
 * rodzaju. Gdy trwa akcja taktyczna (aktywny system), od razu pokazujemy jej
 * kroki. Asystent — nie wymusza wyboru, pozwala przełączać rodzaj.
 */
function ActionPhasePanel({
  seats,
  activeSystem,
  tacticalStep,
  systemLabel,
  activePlayerColor,
}: {
  seats: Seat[];
  activeSystem: string | null;
  tacticalStep: string | null;
  systemLabel: string | null;
  activePlayerColor: string | null;
}) {
  // Trwająca akcja taktyczna wymusza zakładkę „taktyczna" (jest aktywny system).
  const [kind, setKind] = useState<ActionKind>("tactical");
  const effectiveKind: ActionKind = activeSystem ? "tactical" : kind;

  return (
    <div className={styles.section}>
      <span className={styles.label}>
        <IconArrowsMove size={11} aria-hidden="true" />
        Action type
      </span>

      {/* Trzy rodzaje akcji jako segmentowany wybór. */}
      <div className={styles.actionKinds} role="tablist" aria-label="Action type">
        {ACTION_KINDS.map((a) => (
          <button
            key={a.kind}
            type="button"
            role="tab"
            className={styles.actionKind}
            data-active={a.kind === effectiveKind || undefined}
            aria-selected={a.kind === effectiveKind}
            // Trwa akcja taktyczna → inne rodzaje zablokowane (najpierw zakończ).
            disabled={!!activeSystem && a.kind !== "tactical"}
            onClick={() => setKind(a.kind)}
            title={a.hint}
          >
            {a.icon}
            <span>{a.label}</span>
          </button>
        ))}
      </div>

      {effectiveKind === "tactical" && (
        <TacticalActionPanel
          activeSystem={activeSystem}
          tacticalStep={tacticalStep}
          systemLabel={systemLabel}
          activePlayerColor={activePlayerColor}
        />
      )}

      {effectiveKind === "strategy" && (
        <div className={styles.kindBody}>
          <FollowQueue seats={seats} />
          <StrategicActionControl activePlayerColor={activePlayerColor} seats={seats} />
        </div>
      )}

      {effectiveKind === "component" && (
        <div className={styles.kindBody}>
          <span className={styles.prodNote}>
            A Component Action means using a component marked "ACTION" (Action
            Card, leader, action technology, relic). Resolve it at the table and
            record the effect on the board. Dedicated pickers will arrive in
            stage E4.
          </span>
          <span className={styles.prodNote}>
            Exhaust planets, technologies and leaders by right-clicking the
            component in the player panel (the "Exhaust / Ready" menu).
          </span>
        </div>
      )}
    </div>
  );
}

/**
 * Akcja strategiczna (faza akcji): aktywny gracz ZAGRYWA swoją kartę strategii —
 * rozstrzyga primary i otwiera okno secondary dla pozostałych (RULES.md 30). To
 * realny przycisk (wcześniej była tylko notka „rozlicz przy stole"). Kartę można
 * zagrać raz; po zagraniu pokazujemy, że czeka na secondary (panel okna u góry).
 */
function StrategicActionControl({
  activePlayerColor,
  seats,
}: {
  activePlayerColor: string | null;
  seats: Seat[];
}) {
  const { playStrategyCard } = useBoardEditor();
  const { data: cards } = useStrategyCards();
  const [busy, setBusy] = useState(false);

  const active = seats.find((s) => s.player.color === activePlayerColor);
  // Numery kart aktywnego gracza (z jego scs) jeszcze NIE zagrane (nie exhausted).
  const myCards = (cards ?? []).filter((c) => c.picked_by === active?.player.discordId);

  if (!active) {
    return (
      <span className={styles.prodNote}>
        No active player — cannot play a Strategy Card.
      </span>
    );
  }
  if (myCards.length === 0) {
    return (
      <span className={styles.prodNote}>
        {active.name} has no Strategy Card to play.
      </span>
    );
  }

  const run = async (fn: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    try {
      await fn();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className={styles.scList}>
      {myCards.map((card) => (
        <button
          key={card.initiative}
          type="button"
          className={styles.scCard}
          data-picked={card.exhausted || undefined}
          disabled={busy || card.exhausted}
          onClick={() =>
            void run(() =>
              playStrategyCard(active.player.discordId, card.initiative),
            )
          }
          title={
            card.exhausted
              ? `${card.name} already played (awaiting secondary)`
              : `Play ${card.name} (primary + secondary window)`
          }
        >
          <span
            className={styles.disc}
            style={toneStyle({ "--scc": SC_TONE[card.initiative] })}
          >
            {card.initiative}
          </span>
          <span className={styles.scName}>
            {card.exhausted ? `${card.name} — played` : `Play: ${card.name}`}
          </span>
        </button>
      ))}
    </div>
  );
}

/**
 * Sterowanie przepływem gry (God-Mode / krokowa rozgrywka): zakończ turę, pas,
 * następna faza, nowa runda. Wywołuje endpointy przepływu (commit → historia).
 */
export function PhaseControls({
  gameState,
  activePlayer,
  canPass = true,
  passBlockReason = null,
}: {
  gameState: GameState;
  /** „Gracz pulpitu" (PlayerData) — jego kolor porównujemy z mówcą. */
  activePlayer?: PlayerData | null;
  /** Czy aktywny gracz może spasować (po akcji strategicznej — RULES.md 31.2). */
  canPass?: boolean;
  /** Powód blokady pasa (tooltip), gdy ``canPass`` === false. */
  passBlockReason?: string | null;
}) {
  const { endTurn, passTurn, nextPlayer, phaseStep } = useBoardEditor();
  const [busy, setBusy] = useState(false);
  // Potwierdzenie pasa (pas ≠ koniec tury — RULES.md 31.5).
  const [confirmingPass, setConfirmingPass] = useState(false);

  const run = async (fn: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    try {
      await fn();
    } finally {
      setBusy(false);
    }
  };

  const phase = gameState.phase;
  const isAction = phase === "action";
  const isStatus = phase.startsWith("status");
  // Zainicjowana faza statusu (RULES.md 41) jest prowadzona panelem kroków; stary
  // przycisk „Next player" zostaje tylko dla statusu wprowadzonego God-Mode.
  const statusInSteps = isStatus && gameState.status != null;
  const isAgenda = phase.startsWith("agenda");
  // Zainicjowana faza agendy (RULES.md 51) prowadzi okno Rady (AgendaOverlay).
  const agendaInSteps = isAgenda && gameState.agendaPhase != null;
  // Otwarte okno czasowe (secondary itp.) blokuje End turn (RULES.md 31.6).
  const windowOpen = gameState.pendingWindow != null;
  // T-0863: the held end-of-turn window (TURN/END REACTION) hides End turn here too - it
  // closes by itself and hands the turn over.
  const turnEndWindowOpen = isTurnEndWindow(gameState.pendingWindow);
  // Czy aktywny gracz już spasował / wykonał akcję w tej turze (RULES.md 31.5/31.7).
  // Puppets on a String: a passed player's extra action - still passed, yet acting.
  const bonusAction = activePlayer?.bonusAction === true;
  const hasPassed = activePlayer?.passed === true && !bonusAction;
  const tookAction = activePlayer?.tookActionThisTurn === true;
  // T-0863: a forced end (Coup d'Etat) leaves took_action_this_turn false; the ended turn
  // still lets the player decline the held window / take an affordable expedition.
  const turnEndedEarly = activePlayer?.turnEndedEarly === true;
  const turnBlockers = turnButtonBlockers({
    turnEndWindowOpen,
    turnEndedEarly,
    productionGrant: gameState.productionGrant,
    pendingThundersEdge: gameState.thundersEdge?.pendingPlacement === true,
  });
  // End turn możliwy dopiero po akcji lub pasie i gdy nie trwa okno czasowe.
  const canEndTurn =
    isAction &&
    (tookAction || hasPassed || turnEndedEarly) &&
    !windowOpen &&
    turnBlockers.endTurn === null;
  const nudgeEndTurn = canEndTurn;
  const endLabel = turnEndLabel(turnEndedEarly);
  // T-0276: the phase advances by itself - no "Next phase" button (see TurnControls).
  return (
    <div className={styles.controls}>
      {/* Faza akcji: główna akcja to „Zakończ turę" (duży, wyróżniony). Pas już
          NIE oddaje tury — oznacza gracza spasowanym, turę kończy End turn. */}
      {isAction && (
        <>
          {!turnEndWindowOpen && (
            <button
              type="button"
              className={buttonClass("primary", "md", styles.ctlPrimary)}
              data-nudge={nudgeEndTurn ? "true" : undefined}
              disabled={busy || !canEndTurn}
              onClick={() => void run(() => endTurn())}
              title={
                turnBlockers.endTurn ??
                (windowOpen
                  ? "Wait — every player must decide on the secondary first"
                  : gameState.activeSystem != null
                    ? "End the tactical action and hand over (blocked while a combat or invasion is unresolved)"
                    : hasPassed
                      ? "You passed — end your turn to hand over"
                      : tookAction
                        ? "End your turn to hand over"
                        : "Take an action or pass before ending your turn")
              }
            >
              {endLabel}
            </button>
          )}
          <button
            type="button"
            className={buttonClass("default", "sm", styles.ctlBtn)}
            disabled={
              busy || hasPassed || bonusAction || tookAction || !canPass ||
              turnBlockers.pass !== null
            }
            onClick={() => setConfirmingPass(true)}
            title={
              turnBlockers.pass ??
              (hasPassed || bonusAction
                ? `You already passed — hand over with ${endLabel}`
                : tookAction
                  ? `You already acted this turn — ${endLabel} instead`
                  : canPass
                    ? "Pass — then End turn to hand over"
                    : (passBlockReason ?? "You cannot pass yet."))
            }
          >
            Pass
          </button>
          {/* Dlaczego pas jest zablokowany — czytelna podpowiedź przy przycisku. */}
          {!canPass && !hasPassed && passBlockReason && (
            <span className={styles.passHint}>{passBlockReason}</span>
          )}
          {/* Trzeba najpierw wykonać akcję albo spasować (RULES.md 31.7). */}
          {!tookAction && !hasPassed && !turnEndedEarly && !windowOpen && (
            <span className={styles.passHint}>
              Take an action or pass, then End turn.
            </span>
          )}
          {/* Po akcji/pasie: przypomnienie, że tura wciąż trzeba oddać. */}
          {turnEndWindowOpen && (
            <span className={styles.passedHint}>End of turn. Its effects are used or declined first.</span>
          )}
          {canEndTurn && (
            <span className={styles.passedHint}>
              {hasPassed
                ? `You passed — now press ${endLabel} to hand over.`
                : `Action done — press ${endLabel} to hand over.`}
            </span>
          )}
          <AppModal
            opened={confirmingPass}
            onClose={() => setConfirmingPass(false)}
            title="Pass this round?"
            size={420}
          >
            <Stack gap="md">
              <Text size="sm">
                Passing ends your turns for this Action Phase. You still have to
                hand over this turn with <b>End turn</b> afterwards.
              </Text>
              <Group justify="flex-end" gap="sm">
                <Button
                  variant="default"
                  disabled={busy}
                  onClick={() => setConfirmingPass(false)}
                >
                  Cancel
                </Button>
                <Button
                  disabled={busy}
                  {...tutorialTarget(TUTORIAL_TARGETS.passConfirm)}
                  onClick={() =>
                    void run(() =>
                      passTurn().finally(() => setConfirmingPass(false)),
                    )
                  }
                >
                  Yes, pass
                </Button>
              </Group>
            </Stack>
          </AppModal>
        </>
      )}
      {/* Faza statusu: „Next player" KOŃCZY krok gracza i przesuwa dalej. Wołamy
          BEZ player_id — backend adresuje swojego aktywnego gracza (BUG 1). */}
      {isStatus && !statusInSteps && (
        <button
          type="button"
          className={buttonClass("primary", "md", styles.ctlPrimary)}
          disabled={busy}
          onClick={() => void run(() => phaseStep())}
          title="Finish your Status step and pass to the next player"
        >
          Next player
        </button>
      )}
      {/* Faza agendy: „Pass" kończy część gracza, „Next player" tylko przewija.
          Oba BEZ player_id — backend adresuje swojego aktywnego gracza. */}
      {isAgenda && !agendaInSteps && (
        <>
          <button
            type="button"
            className={buttonClass("default", "sm", styles.ctlBtn)}
            disabled={busy}
            onClick={() => void run(() => phaseStep())}
            title="Pass — decline your reaction/vote this agenda"
          >
            Pass
          </button>
          <button
            type="button"
            className={buttonClass("default", "sm", styles.ctlBtn)}
            disabled={busy}
            onClick={() => void run(() => nextPlayer())}
            title="Pass the floor to the next player (no pass recorded)"
          >
            Next player
          </button>
        </>
      )}
      {/* T-0276: the phase advances by itself once nothing is pending - no operator
          "Next phase"/"New round" buttons here. God-Mode keeps "Skip phase" elsewhere. */}
    </div>
  );
}

/**
 * Header lines of the plate (PT-10). Open: the full phase label and the round as
 * meta, as before. Collapsed to its one-line plate: the label shortens first
 * ("Action phase" -> "Action · R2") so the active player's name gets the
 * remaining width on its own - ellipsised only at the very end, with the full
 * name in `metaTitle`. Exported for tests.
 */
export function plateHeaderText({
  label,
  round,
  isOpen,
  activeName,
}: {
  label: string;
  round: number | undefined;
  isOpen: boolean;
  activeName: string | null;
}): { label: string; meta: string; metaTitle?: string } {
  if (isOpen) return { label, meta: round ? `R${round}` : "" };
  const shortLabel = label.replace(/ phase$/i, "");
  return {
    label: round ? `${shortLabel} · R${round}` : shortLabel,
    meta: activeName ?? "",
    metaTitle: activeName ?? undefined,
  };
}

/**
 * The game-state plate: whose move it is and what they are doing. A phase
 * track sits on top, the current actor is called out in a faint wash of their
 * colour, and the body follows the phase. Collapsed, it is one line.
 */
function GameStatePanelContent({
  gameState,
  playerData,
  round,
  locations,
}: {
  gameState: GameState;
  playerData: PlayerData[];
  round: number | undefined;
  locations: Locations;
}) {
  const [isOpen, setIsOpen] = useGameStatePanelOpen();
  const drag = useDraggablePanel("game-state");
  // Na telefonie panel dokuje się paskiem nad planszą (CSS), więc nie pozwalamy
  // mu „pływać" — przesuwanie ma sens tylko na desktopie z wolną przestrzenią.
  const dragEnabled = !isMobileDevice();
  const { aside, folded, toggle } = useStepAside();
  // Slot HUD „lewa góra": dok akcji taktycznej (lewy dół) kończy się pod tym panelem.
  useHudMetric(
    drag.el,
    "--hud-gsp-bottom",
    (rect) => rect.bottom,
    dragEnabled && !drag.isMoved && !folded,
  );
  // A low screen during a tactical action: the tactical window needs the room under this header.
  const crowded = useCrowdedOut(dragEnabled && !drag.isMoved ? drag.el : null);
  const [openAnyway, setOpenAnyway] = useState(false);
  useEffect(() => {
    if (!crowded) setOpenAnyway(false);
  }, [crowded]);
  const open = crowded ? openAnyway : isOpen;
  const { phase, activeCombat } = gameState;
  const config = PHASE_CONFIGS[phase];
  const tone = activeCombat ? TONE.combat : config.tone;
  const label = activeCombat ? "Combat" : config.label;
  const header = plateHeaderText({
    label,
    round,
    isOpen: open,
    activeName: gameState.activePlayer
      ? playerNameForColor(playerData, gameState.activePlayer)
      : null,
  });

  return (
    <>
      {aside && (
        <FoldTab
          slot="phase"
          name="Phase panel"
          target={TUTORIAL_TARGETS.phasePanel}
          open={!folded}
          onToggle={toggle}
          icon={<IconClockHour4 size={15} aria-hidden="true" />}
        >
          {round ? `${label} · R${round}` : label}
        </FoldTab>
      )}
      <section
        className={cx(hud.plate, styles.panel)}
        data-chrome
        style={{
          ...toneStyle({ "--ph": tone }),
          ...(dragEnabled ? drag.style : {}),
          ...(folded ? { display: "none" } : {}),
        }}
        aria-label="Game state"
        {...tutorialTarget(TUTORIAL_TARGETS.phasePanel)}
        ref={drag.ref}
        data-open={open || undefined}
        data-dragging={(dragEnabled && drag.isDragging) || undefined}
        data-window-slot="game-state"
        data-draggable-panel
      >
        <PlateHeader
          label={header.label}
          meta={header.meta}
          metaTitle={header.metaTitle}
          isOpen={open}
          onToggle={() => (crowded ? setOpenAnyway(!open) : setIsOpen(!open))}
          onHandlePointerDown={dragEnabled ? drag.onHandlePointerDown : () => {}}
          onResetPosition={dragEnabled ? drag.reset : () => {}}
        />
        <Collapse in={open} id={DETAILS_ID} transitionDuration={160}>
          <PhaseTrack phase={phase} />
          {/* Pływający panel „Game state" = TYLKO status/informacja (bez klikalnych
              akcji). Funkcjonalność (faza akcji, sterowanie turą/rundą) żyje w innych
              miejscach — tu jej nie renderujemy (``variant="info"``). */}
          <PlateBody
            gameState={gameState}
            playerData={playerData}
            locations={locations}
            variant="info"
          />
        </Collapse>
        {/* „What now?” samouczka = część tego panelu (dawniej osobne okno w lewym dole,
            nachodziło na panel i czat). Widoczna także przy zwiniętym panelu fazy. */}
        {(!crowded || openAnyway) && <CoachSection />}
      </section>
    </>
  );
}

export function GameStatePanel() {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const gameData = useGameData();
  const playerData = gameData?.playerData ?? [];

  if (!gameState?.phase || gameState.phase === "unknown") return null;

  return (
    <GameStatePanelContent
      gameState={gameState}
      playerData={playerData}
      round={gameData?.gameRound}
      locations={{
        system: systemLabel(gameState.activeSystem, gameData?.tiles),
        combat: systemLabel(
          gameState.activeCombat?.system ?? null,
          gameData?.tiles,
        ),
      }}
    />
  );
}

/**
 * Same kontrolki akcji co w ``GameStatePanel`` (okno czasowe + panel fazy/akcji
 * taktycznej + baner odrzuconej akcji), ale BEZ pływającej/przeciąganej obudowy —
 * do osadzenia w zakładce (``Player_Tab``, zadanie 13.2). Reużywa ten sam
 * ``PlateBody`` (jedno źródło logiki akcji) i te same hooki danych web-data,
 * więc panel i zakładka zawsze pokazują ten sam stan gry.
 *
 * Akcje sterowane są przez ``pendingWindow``/``tacticalStep`` z ``gameState``
 * (R12.2). Akcja nielegalna → endpoint zwraca 422 → ``PhaseNoticePanel`` (u góry
 * ekranu) pokazuje komunikat; stan gry pozostaje bez zmian (R12.3 —
 * egzekwowane po stronie core/API). Zwraca ``null``, gdy brak sensownej fazy.
 */
export function GameStateActionControls() {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const gameData = useGameData();
  const playerData = gameData?.playerData ?? [];

  if (!gameState?.phase || gameState.phase === "unknown") return null;

  return (
    <PlateBody
      gameState={gameState}
      playerData={playerData}
      locations={{
        system: systemLabel(gameState.activeSystem, gameData?.tiles),
        combat: systemLabel(
          gameState.activeCombat?.system ?? null,
          gameData?.tiles,
        ),
      }}
      variant="full"
    />
  );
}
