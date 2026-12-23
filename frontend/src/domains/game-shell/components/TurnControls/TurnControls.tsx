import { useState, type CSSProperties } from "react";
import {
  IconArrowsExchange,
  IconBolt,
  IconCompass,
  IconCrosshair,
  IconHandStop,
  IconInfoCircle,
  IconPlayerPlayFilled,
  IconPlayerTrackNextFilled,
  IconSparkles,
  IconTarget,
} from "@tabler/icons-react";
import { useBoardEditor, type StrategyCardState } from "@/api/useBoardEditor";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { FoldTab } from "@/domains/navigation/FoldTab";
import { useStepAside } from "@/domains/navigation/useTableView";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { MoreBelowAnchor, Stack, buttonClass } from "@/ds";
import { SC_NAMES } from "@/entities/data/strategyCardColors";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { getStrategyCardById, getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import { useDomPresence } from "@/hooks/useDecisionZone";
import { useDraggablePanel } from "@/hooks/useDraggablePanel";
import { useHudMetric } from "@/hooks/useHudMetric";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { DetailsCard, type DetailsCardColor } from "@/shared/ui/DetailsCard";
import hud from "@/shared/ui/hudChrome.module.css";
import { PANEL_DRAG_TOOLTIP } from "@/shared/ui/panelDragTooltip";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { useSettingsStore } from "@/state/appStore";
import { ReactionSettings } from "./ReactionSettings";
import { TurnDialogs } from "./TurnDialogs";
import { useTurnActions } from "./useTurnActions";
import styles from "./TurnControls.module.css";

/**
 * The strategy-card table is UP (T-0520): its root carries the state flags
 * ``data-decision-zone`` (present, not hidden over the player areas) and
 * ``data-tutorial-id="strategy-cards"``, and ``data-collapsed`` while minimised to its banner.
 * The same selector hides the own slot in CSS (TurnControls.module.css, same frame); here it
 * drives ``inert`` + the tour target, so a hidden slot can neither be tabbed to nor ringed by
 * the tour. Keyed on these flags, never on the table's accessible name.
 */
export const STRATEGY_TABLE_UP_SELECTOR =
  '[data-decision-zone][data-tutorial-id="strategy-cards"]:not([data-collapsed])';

/* Initiative → wariant koloru DetailsCard (tooltip treści) — jak w StrategyCardTable. */
const SC_DETAILS_COLOR: Record<number, DetailsCardColor> = {
  1: "red",
  2: "orange",
  3: "yellow",
  4: "green",
  5: "teal",
  6: "cyan",
  7: "blue",
  8: "violet",
};

/* Initiative → barwa karty (fallback glow, gdy brak colourHexCode w danych). */
const SC_HUE: Record<number, string> = {
  1: "#ec1c24",
  2: "#f69421",
  3: "#fff200",
  4: "#39b54a",
  5: "#00a99d",
  6: "#008ed4",
  7: "#15489f",
  8: "#752b90",
};

/**
 * Phone only since T-0867; the desktop screen draws the same `useTurnActions` as `GameScreen/Wheel.tsx`.
 *
 * Sterowanie turą aktywnego gracza — PRZYPIĘTE na mapie, ODDZIELNE od ręki kart.
 *
 * Dwie osobne strefy „jak rzeczy przed graczem":
 *  - .cardZone (lewy dół): karta strategii jako DUŻY obrazek PNG, lekko przechylona
 *    (leży na stole), prostuje się i unosi na hover; zagranie = nakładka „Play"
 *    pojawiająca się na hover (NIE osobny przycisk);
 *  - .actionZone (lewy dół): elegancki panel akcji tury (faza + gracz w nagłówku,
 *    duże przyciski z ikonami i poświatą) — Pass / Component action / End turn /
 *    Next phase. „Component action" (RULES.md 31.8) otwiera modal „co zagrałeś?"
 *    (karty akcji z oknem „Action" + opcja dla reliktu/techu/zdolności); na razie
 *    tylko rejestruje akcję tury, bez mechaniki konkretnego komponentu.
 *
 * Render tylko w fazie akcji/strategii i gdy jest aktywny gracz (inaczej null).
 */
export function TurnControls() {
  const { skipPhase, skipPlayer } = useBoardEditor();
  // God-Mode (Settings -> Testing), in a network game for the host only (RULES.md 44.2).
  const { data: networkMe } = useNetworkMe();
  const skipPhasesEnabled =
    useSettingsStore((s) => s.settings.skipPhases) && (!networkMe?.network || networkMe.host);
  const cardDrag = useDraggablePanel("turn-cards");
  const actionDrag = useDraggablePanel("turn-actions");
  // Both step aside together while the player areas are on screen.
  const { aside, folded, toggle } = useStepAside();
  // The strategy table is up: the own slot is inert and out of the tour while hidden (T-0520).
  const strategyTableUp = useDomPresence(STRATEGY_TABLE_UP_SELECTOR);
  // The cards follow the panel's top edge in the left column.
  useHudMetric(actionDrag.el, "--hud-action-top", (rect) => rect.top, !actionDrag.isMoved && !folded);
  const t = useTurnActions();
  if (!t) return null;
  const { gameState, active, busy, run, can, why, phase, inAction, isAction, isTurnPlayer, isAgenda, myCards } = t;
  const { windowOpen, turnEndWindowOpen, hasPassed, inTacticalAction, activateMode, toggleActivateMode, canEndTurn } = t;
  const hasCard = myCards.length > 0;
  const isStrategy = phase === "strategy";
  const phaseLabel = isAgenda
    ? "Agenda phase"
    : phase.startsWith("status")
      ? "Status phase"
      : inAction ? "Action phase" : isStrategy ? "Strategy phase" : "Turn";
  const activeName = getPlayerFactionDisplayName(active);
  // During a tactical action the next step is in its own panel: End turn stays quiet.
  const endTurnIsNext = canEndTurn && !inTacticalAction;

  let turnHint: { ok: boolean; text: string } | null = null;
  if (isAction) {
    if (activateMode && !inTacticalAction) {
      turnHint = { ok: true, text: "Click a system on the map to activate it." };
    } else if (turnEndWindowOpen) {
      turnHint = { ok: true, text: t.myEffects ? "End of turn. Use or decline your effects." : "End of turn. Others are deciding." };
    } else if (windowOpen) {
      turnHint = { ok: false, text: "Waiting for secondary decisions." };
    } else if (canEndTurn) {
      turnHint = {
        ok: true,
        text: hasPassed
          ? `You passed. Press ${t.endLabel}.`
          : t.turnEndedEarly && can.expedition
            ? `An expedition is still possible. Or press ${t.endLabel}.`
            : `Action done. Press ${t.endLabel}.`,
      };
    } else if (!t.canPassNow && !hasPassed) {
      turnHint = { ok: false, text: "Play your Strategy Card first to pass." };
    }
  }

  return (
    <>
      {aside && (
        <FoldTab
          slot="turn"
          name="Turn panel and Strategy Card"
          target={TUTORIAL_TARGETS.turnControls}
          open={!folded}
          onToggle={toggle}
          alert={isTurnPlayer}
          icon={<IconBolt size={15} aria-hidden="true" />}
        >
          {isTurnPlayer ? "Your turn" : "Turn & Strategy Card"}
        </FoldTab>
      )}
      {/* STREFA KARTY — karta w SLOCIE (wyznaczone miejsce przy stole). Slot ma
          stały kształt karty i jest widoczny także, gdy karty nie ma (pusty zarys). */}
      <div
        className={styles.cardZone}
        aria-label="Your Strategy Card"
        // The status window must keep its buttons clear at 1366: the card zone goes behind it.
        data-status-phase={(phase.startsWith("status") && !t.looseStatus) || undefined}
        // While the strategy table is up the slot is hidden: inert (no tab stop on the Play
        // button) and no tour target, so the tour never rings an invisible slot (T-0520).
        data-strategy-table={strategyTableUp || undefined}
        inert={strategyTableUp || undefined}
        {...(strategyTableUp ? {} : tutorialTarget(TUTORIAL_TARGETS.ownStrategyCard))}
        ref={cardDrag.ref}
        style={folded ? { ...cardDrag.style, display: "none" } : cardDrag.style}
        data-chrome
        data-window-slot="turn-cards"
        data-draggable-panel
        data-dragging={cardDrag.isDragging || undefined}
      >
        <div
          className={styles.dragGrip}
          onPointerDown={cardDrag.onHandlePointerDown}
          onDoubleClick={cardDrag.reset}
          title={PANEL_DRAG_TOOLTIP}
        >
          <span aria-hidden="true" />
        </div>
        <div className={styles.cards}>
          {hasCard ? (
            myCards.map((card, i) => (
              <div key={card.initiative} className={styles.slot} data-filled>
                <StrategyCardImage
                  card={card}
                  index={i}
                  canPlay={t.canAct && !card.exhausted}
                  busy={busy}
                  onPlay={() => t.playStrategyCard(card.initiative)}
                />
              </div>
            ))
          ) : (
            <div className={styles.slot}>
              <div className={styles.slotEmpty}>
                <IconBolt size={18} aria-hidden="true" />
                <span>
                  {isStrategy ? "Pick a Strategy Card" : "Strategy Card"}
                </span>
              </div>
            </div>
          )}
        </div>
      </div>

      <div
        className={`${hud.plate} ${styles.actionZone}`}
        aria-label="Turn actions"
        {...tutorialTarget(TUTORIAL_TARGETS.turnControls)}
        ref={actionDrag.ref}
        style={folded ? { ...actionDrag.style, display: "none" } : actionDrag.style}
        data-chrome
        data-window-slot="turn-actions"
        data-draggable-panel
        data-dragging={actionDrag.isDragging || undefined}
      >
        <header
          className={styles.actionHead}
          data-grab
          onPointerDown={actionDrag.onHandlePointerDown}
          onDoubleClick={actionDrag.reset}
          title={PANEL_DRAG_TOOLTIP}
        >
          {active.faction && (
            <CircularFactionIcon faction={active.faction} size={22} />
          )}
          <span className={styles.actionHeadText}>
            <small className={styles.actionPhase}>{phaseLabel}</small>
            <b className={styles.actionWho}>{activeName}</b>
          </span>
          {/* Ustawienia reakcji poza turą - wszystkie w jednym miejscu (RULES.md 54.11-54.12). */}
          <ReactionSettings
            player={active}
            quickWindows={gameState?.quickReactionWindows}
            inCombat={Boolean(gameState?.activeCombat)}
            othersTurn={phase === "action" && gameState?.activeTurnPlayer != null && !isTurnPlayer}
          />
        </header>

        <div className={styles.actionBtns}>
          {/* Faza AKCJI: Pass (po akcji strategicznej) + End turn. Pas otwiera MODAL
              potwierdzenia (bez przerzucania layoutu panelu — RULES.md 31.5). End turn
              możliwy dopiero po akcji lub pasie (RULES.md 31.7). */}
          {inAction && (
            <>
              {/* Akcja TAKTYCZNA — aktywacja systemu (główna akcja fazy akcji). Gdy akcja
                  już trwa, pokazujemy wskaźnik „w toku" (kroki w panelu taktycznym).
                  Inaczej: toggle trybu „wskaż system" (klik w kafelek aktywuje). */}
              {inTacticalAction ? (
                <div
                  className={styles.tacticalLive}
                  title="Tactical action in progress — resolve the steps in the tactical panel"
                >
                  <IconCrosshair size={16} aria-hidden="true" />
                  <span>Tactical action in progress</span>
                </div>
              ) : (
                <button
                  type="button"
                  className={buttonClass(
                    activateMode ? "filled" : endTurnIsNext ? "default" : "primary",
                    "lg",
                    styles.row,
                    styles.tactical,
                  )}
                  style={{ "--d": "0ms" } as CSSProperties}
                  {...tutorialTarget(TUTORIAL_TARGETS.activateSystem)}
                  data-on={activateMode || undefined}
                  disabled={!can.activate}
                  onClick={() => toggleActivateMode()}
                  title={why.activate}
                >
                  <IconTarget size={16} aria-hidden="true" />
                  <span>
                    {activateMode ? "Pick a system on the map…" : "Activate system"}
                  </span>
                </button>
              )}
              <button
                type="button"
                className={buttonClass("default", "md", styles.tile, styles.pass)}
                {...tutorialTarget(TUTORIAL_TARGETS.pass)}
                style={{ "--d": "60ms" } as CSSProperties}
                disabled={!can.pass}
                onClick={() => t.setDialog("pass")}
                title={why.pass}
              >
                <IconHandStop size={16} aria-hidden="true" />
                <span>Pass</span>
              </button>
              {/* Akcja komponentu (RULES.md 31.8) — karta akcji „Action", relikt,
                  tech, zdolność. Otwiera modal „co zagrałeś?"; na razie tylko
                  rejestruje akcję (bez mechaniki komponentu). */}
              <button
                type="button"
                className={buttonClass("default", "md", styles.tile, styles.component)}
                {...tutorialTarget(TUTORIAL_TARGETS.component)}
                style={{ "--d": "120ms" } as CSSProperties}
                disabled={!can.component}
                onClick={() => t.setDialog("component")}
                title={why.component}
              >
                <IconSparkles size={16} aria-hidden="true" />
                <span>Component</span>
              </button>
              {/* Transakcja z sąsiadem (RULES.md 47) — NIE jest akcją tury: wolno ją
                  rozstrzygnąć w dowolnym momencie tury (także po akcji/pasie i w
                  trakcie walki/okna), więc przycisk nie zależy od took_action/passed. */}
              <button
                type="button"
                className={buttonClass("default", "md", styles.tile, styles.transaction)}
                {...tutorialTarget(TUTORIAL_TARGETS.transaction)}
                style={{ "--d": "150ms" } as CSSProperties}
                disabled={!can.transaction}
                onClick={() => t.setTransactionOpen(true)}
                title={why.transaction}
              >
                <IconArrowsExchange size={16} aria-hidden="true" />
                <span>Transaction</span>
              </button>
              {/* T-0863: hidden while the held end-of-turn window is open - the window
                  closes by itself and hands the turn over; End turn returns afterwards
                  (the expedition decline when only that is left). */}
              {!turnEndWindowOpen && (
                <button
                  type="button"
                  className={buttonClass(endTurnIsNext ? "primary" : "default", "lg", styles.row)}
                  style={{ "--d": "180ms" } as CSSProperties}
                  {...tutorialTarget(TUTORIAL_TARGETS.endTurn)}
                  data-nudge={endTurnIsNext ? "true" : undefined}
                  disabled={!can.endTurn}
                  onClick={t.endTurn}
                  title={why.endTurn}
                >
                  <IconPlayerTrackNextFilled size={16} aria-hidden="true" />
                  <span>{t.endLabel}</span>
                </button>
              )}
              {/* Thunder's Edge expedition (RULES.md 50) - at the END of the turn (after the last
                  action or after passing), one slice per turn. Under End turn; visible while any
                  slice is still free. */}
              {t.hasFreeExpedition && (
                <button
                  type="button"
                  className={buttonClass("default", "sm", styles.row, styles.transaction)}
                  style={{ "--d": "210ms" } as CSSProperties}
                  disabled={!can.expedition}
                  onClick={() => t.setDialog("expedition")}
                  title={why.expedition}
                >
                  <IconCompass size={16} aria-hidden="true" />
                  <span>Expedition</span>
                </button>
              )}
            </>
          )}

          {/* Faza STATUS: „Next player" KOŃCZY krok gracza (passed=True) i przesuwa
              dalej — po komplecie kroków mówca dostaje „Next phase". Wołamy BEZ
              player_id: backend adresuje swojego ``active_player_id`` (unikamy
              rozjazdu „gracza pulpitu" useDeskPlayer z realnym aktywnym — BUG 1). */}
          {t.looseStatus && (
            <button
              type="button"
              className={buttonClass("primary", "lg", styles.row)}
              style={{ "--d": "0ms" } as CSSProperties}
              disabled={busy}
              onClick={t.phaseStep}
              title="Finish your Status step and pass to the next player"
            >
              <IconPlayerTrackNextFilled size={16} aria-hidden="true" />
              <span>Next player</span>
            </button>
          )}

          {/* Faza AGENDA: „Pass" KOŃCZY część gracza (reakcja/głos), „Next player"
              tylko przewija wskaźnik bez kończenia kogokolwiek. Oba BEZ player_id —
              backend adresuje swojego aktywnego gracza. */}
          {t.looseAgenda && (
            <>
              <button
                type="button"
                className={buttonClass("default", "md", styles.row, styles.pass)}
                style={{ "--d": "0ms" } as CSSProperties}
                disabled={busy}
                onClick={t.phaseStep}
                title="Pass — decline your reaction/vote this agenda"
              >
                <IconHandStop size={16} aria-hidden="true" />
                <span>Pass</span>
              </button>
              <button
                type="button"
                className={buttonClass("primary", "lg", styles.row)}
                style={{ "--d": "60ms" } as CSSProperties}
                disabled={busy}
                onClick={t.nextPlayer}
                title="Pass the floor to the next player (no pass recorded)"
              >
                <IconPlayerTrackNextFilled size={16} aria-hidden="true" />
                <span>Next player</span>
              </button>
            </>
          )}

          {/* Faza AGENDA: transakcje z KAŻDYM graczem przy każdej agendzie (RULES.md 47.5) -
              ten sam stół co w fazie akcji (też z okna Rady). */}
          {isAgenda && (
            <button
              type="button"
              className={buttonClass("default", "md", styles.row, styles.transaction)}
              style={{ "--d": "90ms" } as CSSProperties}
              disabled={busy}
              onClick={() => t.setTransactionOpen(true)}
              title={why.transaction}
            >
              <IconArrowsExchange size={16} aria-hidden="true" />
              <span>Transaction</span>
            </button>
          )}

          {/* The phase ends by itself when nothing is pending (T-0276) - no button here. */}
        </div>

        {/* Host and testing tools: one quiet row under a line, never as loud as a game action. */}
        {skipPhasesEnabled && (
          <div className={styles.tools} role="group" aria-label="Host and testing tools">
            {/* God-Mode (testy): przeskok fazy z pominięciem bram/okien/wyboru kart. */}
            {skipPhasesEnabled && (
              <button
                type="button"
                className={buttonClass("subtle", "xs", styles.tool)}
                disabled={busy}
                onClick={() => run(skipPhase)}
                title="God Mode: skip to the next phase, ignoring passes, windows and card picks"
              >
                Skip phase
              </button>
            )}

            {/* God-Mode (testy): tura następnego gracza bez akcji/pasa — szybkie
                przełączanie między graczami (tylko faza akcji). */}
            {skipPhasesEnabled && isAction && (
              <button
                type="button"
                className={buttonClass("subtle", "xs", styles.tool)}
                disabled={busy}
                onClick={() => run(skipPlayer)}
                title="God Mode: hand the turn to the next player without taking an action or passing"
              >
                Skip player
              </button>
            )}
          </div>
        )}

        {/* Slot podpowiedzi ma STAŁĄ wysokość w fazie akcji - pojawienie się/zniknięcie
            tekstu nie zmienia rozmiaru panelu (koniec z „skakaniem"). */}
        {inAction && (
          <div className={styles.hintSlot}>
            {!isAction ? (
              <p className={styles.hint}>
                <IconInfoCircle size={13} aria-hidden="true" />
                <span>{`Turn - ${t.turnPlayerName}`}</span>
              </p>
            ) : (
              turnHint && (
                <p className={turnHint.ok ? styles.hintPassed : styles.hint}>
                  <IconInfoCircle size={13} aria-hidden="true" />
                  <span>{turnHint.text}</span>
                </p>
              )
            )}
          </div>
        )}
        <MoreBelowAnchor className={styles.moreBelow} />
      </div>

      <TurnDialogs t={t} />
    </>
  );
}

/**
 * Jedna karta strategii w slocie: obrazek PNG + nakładka „Play"/„Played" na hover
 * ORAZ tooltip z treścią karty (Primary/Secondary) — ten sam wzorzec, co w fazie
 * strategii (``SmoothPopover`` + ``DetailsCard``). Hover otwiera tooltip i pokazuje
 * akcję „Play"; karta jednocześnie prostuje się i unosi ze slotu (CSS).
 */
export function StrategyCardImage({
  card,
  index,
  canPlay,
  busy,
  onPlay,
}: {
  card: StrategyCardState;
  index: number;
  canPlay: boolean;
  busy: boolean;
  onPlay: () => void;
}) {
  const [failed, setFailed] = useState(false);
  const [hovered, setHovered] = useState(false);
  const def =
    getStrategyCardById(card.id) ?? getStrategyCardByInitiative(card.initiative);
  const imageURL = def?.imageURL;
  const showImage = !!imageURL && !failed;
  const name = card.name || SC_NAMES[card.initiative] || "—";
  const hue = def?.colourHexCode || SC_HUE[card.initiative] || "#888";
  const detailsColor =
    SC_DETAILS_COLOR[card.initiative] ?? ("none" as DetailsCardColor);
  const primaryText = (def?.primaryTexts ?? []).join("\n\n");
  const secondaryText = (def?.secondaryTexts ?? []).join("\n\n");

  return (
    <SmoothPopover
      /*
       * The details open on hover and the Play overlay is pressed in the same
       * gesture: the wrapper must exist before the press, or mounting it
       * remounts the card and the click is dropped. One card per slot. T-0070.
       */
      armed
      opened={hovered}
      position="top"
      onChange={setHovered}
    >
      <SmoothPopover.Target>
        <div
          className={styles.card}
          data-played={card.exhausted || undefined}
          style={
            {
              "--sc-hue": hue,
              "--i": index,
            } as CSSProperties
          }
          title={name}
          onMouseEnter={() => setHovered(true)}
          onMouseLeave={() => setHovered(false)}
          onFocus={() => setHovered(true)}
          onBlur={() => setHovered(false)}
        >
          <div className={styles.cardInner}>
            <span className={styles.summary}>{card.initiative} · {name}</span>
            {showImage ? (
              <img
                className={styles.cardImage}
                src={imageURL}
                alt={name}
                draggable={false}
                loading="lazy"
                onError={() => setFailed(true)}
              />
            ) : (
              <div className={styles.cardFallback}>
                <span className={styles.disc}>{card.initiative}</span>
                <span className={styles.name}>{name}</span>
              </div>
            )}

            {/* Nakładka na hover: Play (niezagrana) albo znacznik Played. */}
            {canPlay ? (
              <button
                type="button"
                className={styles.playOverlay}
                data-no-drag
                disabled={busy}
                onClick={onPlay}
                title={`Play ${name} (primary + secondary window)`}
              >
                <IconPlayerPlayFilled size={22} aria-hidden="true" />
                <span>Play</span>
              </button>
            ) : card.exhausted ? (
              <span
                className={styles.playedBadge}
                role="img"
                title="Already used this round"
                aria-label="Already used this round"
              >
                Played
              </span>
            ) : null}
          </div>
        </div>
      </SmoothPopover.Target>

      {/* Tooltip treści karty — jak w StrategyCardTable (Primary/Secondary). */}
      <SmoothPopover.Dropdown p={0}>
        <DetailsCard width={340} color={detailsColor}>
          <Stack gap="md">
            <DetailsCard.Title
              title={`${def?.initiative ?? card.initiative} ${def?.name ?? name}`}
              subtitle={`Strategy card · Initiative ${def?.initiative ?? card.initiative}`}
            />
            {primaryText && (
              <DetailsCard.Section title="Primary" content={primaryText} />
            )}
            {secondaryText && (
              <DetailsCard.Section title="Secondary" content={secondaryText} />
            )}
          </Stack>
        </DetailsCard>
      </SmoothPopover.Dropdown>
    </SmoothPopover>
  );
}

export default TurnControls;
