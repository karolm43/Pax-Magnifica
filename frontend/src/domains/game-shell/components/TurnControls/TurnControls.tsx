import { useCallback, useEffect, useRef, useState, type CSSProperties } from "react";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { useParams } from "react-router-dom";
import {
  IconBolt,
  IconHandStop,
  IconPlayerPlayFilled,
  IconPlayerTrackNextFilled,
  IconInfoCircle,
  IconCards,
  IconSparkles,
  IconUserStar,
  IconFlask,
  IconDiamond,
  IconTarget,
  IconCrosshair,
  IconArrowsExchange,
  IconCompass,
} from "@tabler/icons-react";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { usePlayerData } from "@/api/usePlayerData";
import {
  useBoardEditor,
  useStrategyCards,
  type StrategyCardState,
} from "@/api/useBoardEditor";
import {
  collectComponentActions,
  KIND_LABEL,
  type ComponentActionChoice,
  type ComponentActionKind,
} from "./componentActions";
import {
  getStrategyCardById,
  getStrategyCardByInitiative,
} from "@/entities/lookup/strategyCards";
import { SC_NAMES } from "@/entities/data/strategyCardColors";
import { CircularFactionIcon } from "@/shared/ui/CircularFactionIcon";
import { SmoothPopover } from "@/shared/ui/SmoothPopover";
import { DetailsCard, type DetailsCardColor } from "@/shared/ui/DetailsCard";
import { Button, Group, MoreBelowAnchor, Stack, Text, buttonClass } from "@/ds";
import { AppModal } from "@/shared/ui/AppModal";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { useAppStore, useSettingsStore } from "@/state/appStore";
import { useDraggablePanel } from "@/hooks/useDraggablePanel";
import { PANEL_DRAG_TOOLTIP } from "@/shared/ui/panelDragTooltip";
import { useHudMetric } from "@/hooks/useHudMetric";
import { useDomPresence } from "@/hooks/useDecisionZone";
import { useCanActivateSystem } from "@/domains/map/useCanActivateSystem";
import { useConfirmAndActivate } from "@/domains/map/useConfirmAndActivate";
import { useDeskPlayer } from "./useDeskPlayer";
import { ReactionSettings } from "./ReactionSettings";
import { TransactionModal } from "./TransactionModal";
import { ActionCardPlayModal } from "./ActionCardPlayModal";
import { TechnologyUseModal } from "./TechnologyUseModal";
import { LegendaryUseModal } from "./LegendaryUseModal";
import { FactionComponentUseModal } from "./FactionComponentUseModal";
import { useTechnologyAbilities } from "@/api/useTechnology";
import { useForgeOptions } from "@/api/useRelics";
import { useFactionComponentPlayability } from "@/api/useFactionComponents";
import { ExpeditionModal } from "@/domains/thunders-edge/ExpeditionModal";
import { ComponentInfoButton, type ComponentKind } from "@/domains/cards/components/ComponentInfo";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { FoldTab } from "@/domains/navigation/FoldTab";
import { useStepAside } from "@/domains/navigation/useTableView";
import hud from "@/shared/ui/hudChrome.module.css";
import {
  canExpedition as atEndOfTurnForExpedition,
  isTurnEndWindow,
  turnButtonBlockers,
} from "./expeditionButton";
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

/** Rodzaj źródła akcji → rodzaj komponentu do opisu pod ⓘ (każdy wiersz ma pełną kartę). */
const INFO_KIND: Record<ComponentActionKind, ComponentKind> = {
  "action-card": "actionCard",
  ability: "ability",
  leader: "leader",
  technology: "tech",
  relic: "relic",
  legendary: "legendary",
  breakthrough: "breakthrough",
};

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

/* Ikona wiersza listy akcji komponentu wg rodzaju źródła (karta/zdolność/lider/…). */
const COMPONENT_KIND_ICON: Record<
  ComponentActionKind,
  typeof IconCards
> = {
  "action-card": IconCards,
  ability: IconSparkles,
  leader: IconUserStar,
  technology: IconFlask,
  relic: IconDiamond,
  legendary: IconDiamond,
  breakthrough: IconSparkles,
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
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const { data: webData } = usePlayerData(gameId);
  const { data: cards } = useStrategyCards();
  const {
    playStrategyCard,
    passTurn,
    endTurn,
    playComponentAction,
    forgeRelic,
    nextPlayer,
    phaseStep,
    skipPhase,
    skipPlayer,
  } = useBoardEditor();
  // God-Mode (Settings → Testing): pokaż przycisk przeskoku fazy.
  // Gra sieciowa: God-Mode tylko dla hosta (backend i tak odrzuca innych — RULES.md 44.2).
  const { data: networkMe } = useNetworkMe();
  const skipPhasesEnabled =
    useSettingsStore((s) => s.settings.skipPhases) && (!networkMe?.network || networkMe.host);
  const [busy, setBusy] = useState(false);
  // Oba boxy (karta strategii i panel przycisków) są PRZESUWALNE; pozycje zapisują
  // się w localStorage, dwuklik na uchwycie resetuje do domyślnej.
  const cardDrag = useDraggablePanel("turn-cards");
  const actionDrag = useDraggablePanel("turn-actions");
  // Both step aside together while the player areas are on screen.
  const { aside, folded, toggle } = useStepAside();
  // The strategy table is up: the own slot steps out (CSS hides it in the same frame; this flag
  // makes it inert and takes it out of the tour while hidden - T-0520).
  const strategyTableUp = useDomPresence(STRATEGY_TABLE_UP_SELECTOR);
  // The cards follow the panel's top edge in the left column.
  useHudMetric(actionDrag.el, "--hud-action-top", (rect) => rect.top, !actionDrag.isMoved && !folded);
  // Tryb aktywacji systemu (akcja taktyczna) — współdzielony ze store. Klik przycisku
  // włącza tryb „wskaż system", a klik w kafelek na mapie uruchamia aktywację (ten sam
  // potok, który odbiera panel taktyczny).
  const activateMode = useAppStore((s) => s.activateMode);
  const toggleActivateMode = useAppStore((s) => s.toggleActivateMode);
  const activateRequest = useAppStore((s) => s.activateRequest);
  const clearActivateRequest = useAppStore((s) => s.clearActivateRequest);
  const confirmAndActivate = useConfirmAndActivate();
  // Transaction window open state in the app store (T-0425) so the R shortcut
  // toggles the same modal the Transaction buttons open.
  const transactionOpen = useAppStore((s) => s.transactionOpen);
  const setTransactionOpen = useAppStore((s) => s.setTransactionOpen);
  const setTransactionAvailable = useAppStore((s) => s.setTransactionAvailable);
  const setEndTurnHandler = useAppStore((s) => s.setEndTurnHandler);
  // Krok potwierdzenia pasa: pas jest „jak akcja" i NIE kończy tury — gracz łatwo
  // to przeoczy, więc najpierw pytamy „na pewno?", a po pasie wołamy o oddanie tury.
  const [confirmingPass, setConfirmingPass] = useState(false);
  // Modal akcji komponentu: „co zagrałeś?". Wybór to tylko adnotacja (RULES.md 31.8).
  const [componentOpen, setComponentOpen] = useState(false);
  // Karta akcji wybrana na liście akcji komponentu - otwiera formularz zagrania (RULES.md 53).
  const [playingCard, setPlayingCard] = useState<ComponentActionChoice | null>(null);
  // Technologia wybrana do użycia (akcja „ACTION:" albo zdolność poza akcją) - RULES.md 57.
  const [usingTech, setUsingTech] = useState<{ id: string; name: string } | null>(null);
  // Karta zdolności legendarnej planety z „ACTION:" wybrana do użycia (RULES.md 60.3).
  const [usingLegendary, setUsingLegendary] = useState<{ id: string; name: string } | null>(null);
  // Lider / zdolność frakcji / przełom (RULES.md 61.3): formularz silnika + koszt użycia.
  const [usingFaction, setUsingFaction] = useState<{
    kind: "leader" | "ability" | "breakthrough" | "technology";
    id: string;
    name: string;
  } | null>(null);
  // Transaction window (RULES.md 47): trade with a neighbor + promise tokens.
  // Its open state lives in the app store (T-0425) - see the selectors above.
  // Ekspedycja Thunder's Edge (RULES.md 50): zajęcie plastra na koniec tury.
  const [expeditionOpen, setExpeditionOpen] = useState(false);

  // Pulpit widoczny CAŁY CZAS — pokazuje „gracza pulpitu" (aktywny → mówca →
  // pierwszy). Zwraca null tylko, gdy nie ma żadnego posadzonego gracza.
  const active = useDeskPlayer();
  const { canActivate } = useCanActivateSystem(active);

  // Odbiór kliknięcia w kafelek w trybie aktywacji: gdy store zgłosi pozycję
  // (``activateRequest``), aktywujemy ten system, czyścimy żądanie i wyłączamy tryb.
  // Efekt żyje TU (TurnControls jest zamontowany przez całą fazę akcji), niezależnie
  // od tego, którą zakładkę pokazuje GameStatePanel — dzięki temu przycisk „Activate
  // system" z rogu działa zawsze (Blok A). Hook wołany ZAWSZE (przed early-return).
  const spectator = useIsSpectator();
  // StrictMode runs mount effects twice: handle each request object only once.
  const handledActivateRequest = useRef<typeof activateRequest>(null);
  useEffect(() => {
    if (spectator) return; // a spectator never consumes (or posts) an activation
    if (!activateRequest) return;
    if (handledActivateRequest.current === activateRequest) return;
    handledActivateRequest.current = activateRequest;
    const { position, x, y } = activateRequest;
    clearActivateRequest();
    if (activateMode) toggleActivateMode();
    const point = x != null && y != null ? { x, y } : undefined;
    void confirmAndActivate(position, point);
  }, [
    spectator,
    activateRequest,
    activateMode,
    confirmAndActivate,
    clearActivateRequest,
    toggleActivateMode,
  ]);

  const run = useCallback(
    (fn: () => Promise<void>) => {
      if (busy) return;
      setBusy(true);
      void fn().finally(() => setBusy(false));
    },
    [busy],
  );

  // Turn state the early return below would otherwise hide from the shortcut
  // effects (T-0425). The single `canEndTurn` feeds both the End turn button
  // and Shift+E, so the shortcut follows exactly the button's legality.
  const phase = gameState?.phase ?? "unknown";
  // Pass / End turn make sense only in the action phase and for the player whose
  // turn it IS (not for the speaker fallback between turns). We use
  // ``activeTurnPlayer`` (whose turn, survives a pass), not ``active.active`` -
  // the latter goes dark for a passed player, which hid the buttons when the
  // player played a card and passed while a secondary window was still open
  // (RULES.md 31.4/31.6).
  const isTurnPlayer =
    active != null &&
    gameState?.activeTurnPlayer != null &&
    active.color === gameState.activeTurnPlayer;
  const isAction = phase === "action" && (isTurnPlayer || active?.active === true);
  // The action panel (buttons + hint slot) renders for every seated player during the action
  // phase so its box keeps its size when the turn passes (T-0634). Outside my turn the buttons
  // stay visible but disabled and the hint slot names the turn player; `isAction` stays the
  // "it is my action turn" gate for every button's existing enablement condition.
  const inAction = phase === "action";
  // While an OPEN timing window lasts (e.g. a strategy card's secondary), the
  // active player may NOT end the turn - everyone else decides first
  // (RULES.md 31.6). UI block (readable) + hard backend validation (end_turn -> 422).
  const windowOpen = gameState?.pendingWindow != null;
  // T-0863: the held end-of-turn window is the TURN/END REACTION window - the turn has not
  // handed over yet, so End turn is hidden (the window closes by itself) and the expedition
  // is one of its options (``expeditionButton``).
  const turnEndWindowOpen = isTurnEndWindow(gameState?.pendingWindow);
  // Puppets on a String: a passed player's extra action - still passed, yet acting.
  const bonusAction = active?.bonusAction === true;
  const hasPassed = active?.passed === true && !bonusAction;
  const tookAction = active?.tookActionThisTurn === true;
  // T-0863: a forced end (Coup d'Etat) leaves took_action_this_turn false; the ended turn
  // still lets the player decline the held window / take an affordable expedition.
  const turnEndedEarly = active?.turnEndedEarly === true;
  const turnBlockers = turnButtonBlockers({
    turnEndWindowOpen,
    turnEndedEarly,
    productionGrant: gameState?.productionGrant,
    pendingThundersEdge: gameState?.thundersEdge?.pendingPlacement === true,
  });
  const canEndTurn =
    isAction &&
    (tookAction || hasPassed || turnEndedEarly) &&
    !windowOpen &&
    turnBlockers.endTurn === null;
  // R is allowed only while a Transaction button is rendered and enabled.
  const transactionAvailable =
    active != null && !busy && (isAction || phase.startsWith("agenda"));

  useEffect(() => {
    setEndTurnHandler(canEndTurn ? () => run(() => endTurn()) : null);
    return () => setEndTurnHandler(null);
  }, [canEndTurn, run, endTurn, setEndTurnHandler]);

  useEffect(() => {
    setTransactionAvailable(transactionAvailable);
  }, [transactionAvailable, setTransactionAvailable]);

  useEffect(
    () => () => {
      setTransactionAvailable(false);
      setTransactionOpen(false);
    },
    [setTransactionAvailable, setTransactionOpen],
  );

  if (!active) return null;

  const isStrategy = phase === "strategy";
  // Status: „Next player" kończy krok gracza (/turn/phase-step). Agenda: „Pass"
  // kończy część gracza (/turn/phase-step), „Next player" tylko przewija (/turn/
  // next-player). „Next phase" u mówcy pojawia się wg ``canAdvancePhase``.
  const isStatus = phase.startsWith("status");
  // Zainicjowana faza statusu (RULES.md 41) prowadzi panel kroków (StatusPhasePanel);
  // stary przycisk „Next player" zostaje tylko dla statusu wprowadzonego God-Mode.
  const statusInSteps = isStatus && gameState?.status != null;
  const isAgenda = phase.startsWith("agenda");
  // Zainicjowana faza agendy (RULES.md 51) prowadzi okno Rady (AgendaOverlay): pasy i
  // przewijanie graczy znikają, koniec fazy odblokowuje się po obu agendach.
  const agendaInSteps = isAgenda && gameState?.agendaPhase != null;
  // Faza przechodzi SAMA, gdy nic nie czeka (T-0276): panele nie mają już przycisku „Next phase".
  // Czytelna etykieta fazy w nagłówku pulpitu.
  const phaseLabel = phase.startsWith("agenda")
    ? "Agenda phase"
    : phase.startsWith("status")
      ? "Status phase"
      : phase === "action"
        ? "Action phase"
        : phase === "strategy"
          ? "Strategy phase"
          : "Turn";
  const myCards = (cards ?? []).filter((c) => c.picked_by === active.discordId);
  const hasCard = myCards.length > 0;
  const played = myCards.some((c) => c.exhausted);
  const canPass = !hasCard || played;
  const activeName = getPlayerFactionDisplayName(active);
  // Whose turn it is (off-turn line in the hint slot): the turn player's seat, named like the
  // header names the desk player. Local/solo keeps the desk on the turn player, so it matches.
  const turnPlayer = webData?.playerData?.find(
    (p) => p.color === gameState?.activeTurnPlayer,
  );
  const turnPlayerName = turnPlayer
    ? getPlayerFactionDisplayName(turnPlayer)
    : activeName;

  // Jedna zwięzła podpowiedź (najważniejsza w danym stanie) zamiast stosu chipów.
  // ``ok`` = zielony wariant („zrób następny krok"), inaczej ostrzegawczy.
  // Akcja komponentu (RULES.md 31.8) — dostępna jak każda akcja tury: w fazie akcji,
  // gdy gracz jeszcze nie działał ani nie spasował, i nie trwa okno czasowe.
  // Dopóki zostały akcje (Fleet Logistics = 2 na turę), przyciski akcji są aktywne mimo
  // tookActionThisTurn (to ono odblokowuje End turn). Brak pola = jedna akcja (stare migawki).
  const hasActionLeft = active.actionsLeft != null ? active.actionsLeft > 0 : !tookAction;
  const canComponentAction = isAction && hasActionLeft && !hasPassed && !windowOpen;
  // Akcja TAKTYCZNA (RULES.md 31.7 / R_tactical_action) — aktywacja systemu. Dostępna
  // jak każda akcja tury: faza akcji, gracz jeszcze nie działał ani nie spasował, brak
  // otwartego okna. Trwająca akcja (activeSystem != null) → zamiast przycisku pokazujemy
  // wskaźnik „akcja w toku" (kroki są w panelu taktycznym). Blok A.
  const activeSystem = gameState?.activeSystem ?? null;
  const inTacticalAction = activeSystem != null;
  // Expedition: the end of the turn - after the last action (including the second one from
  // Fleet Logistics) or after passing, with no tactical action running and no open window; a free
  // slice must remain. The rule lives in the engine (`expeditions.expedition_block_reason`), this
  // is its mirror (`expeditionButton.canExpedition`) - no new flags.
  const hasFreeExpedition = Object.values(webData?.expeditions ?? {}).some(
    (slice) => slice.completedBy == null,
  );
  const canExpedition = atEndOfTurnForExpedition({
    isAction,
    hasPassed,
    tookAction,
    turnEndedEarly,
    actionsLeft: active.actionsLeft,
    inTacticalAction,
    windowOpen,
    turnEndWindowOpen,
  });
  // Akcja strategiczna to TEŻ jedna z akcji tury (RULES.md 30.3) — te same warunki.
  const canStrategicAction = canComponentAction;
  // One gold plate in the panel: the step that moves the game on. During a tactical action that
  // step is in the tactical window, so End turn stays available but quiet (no plate, no nudge).
  const endTurnIsNext = canEndTurn && !inTacticalAction;

  let turnHint: { ok: boolean; text: string } | null = null;
  if (isAction) {
    if (activateMode && !inTacticalAction) {
      turnHint = { ok: true, text: "Click a system on the map to activate it." };
    } else if (turnEndWindowOpen) {
      turnHint = { ok: true, text: "End of turn — resolve the options." };
    } else if (windowOpen) {
      turnHint = { ok: false, text: "Waiting for secondary decisions." };
    } else if (canEndTurn) {
      turnHint = {
        ok: true,
        text: hasPassed
          ? "You passed. Press End turn."
          : "Action done. Press End turn.",
      };
    } else if (!canPass && !hasPassed) {
      turnHint = { ok: false, text: "Play your Strategy Card first to pass." };
    }
  }
  // Wszystkie KOMPONENTY Z AKCJĄ („Action") dostępne aktywnemu graczowi: karty akcji
  // z ręki + zdolności frakcji + liderzy + techy + relikty, które posiada. Dane z
  // web-data (``playerData``) + ręki — zero hardkodowania (patrz componentActions.ts).
  const activePlayerData = webData?.playerData?.find(
    (p) => p.color === active.color,
  );
  // Stół transakcji (RULES.md 47.1b): siada gracz PRZY EKRANIE (sieć: ja; lokalnie: pulpit).
  const tradingPlayerData =
    (networkMe?.network
      ? webData?.playerData?.find((p) => p.discordId === networkMe.player_id)
      : undefined) ?? activePlayerData;
  // Pobierane już przy aktywnym przycisku: bez żadnej dostępnej pozycji przycisk jest szary.
  const { data: freeAbilities } = useTechnologyAbilities(
    active.discordId ?? null,
    componentOpen || canComponentAction,
  );
  // Fragmenty reliktów (RULES.md 59.7): „Purge 3 fragments -> relic" to akcja komponentu.
  // Silnik liczy legalne zestawy (typ, dżokery Unknown, tura); pokazujemy typy, które gracz ma.
  const { data: forgeOptions } = useForgeOptions(
    active.discordId ?? null,
    componentOpen || canComponentAction,
  );
  // Karty akcji z ręki NIE są na liście (U4/Z9): zagrywa się je przeciągnięciem z ręki.
  // The engine's own blockers (e.g. Fabrication needs a relic fragment) grey out abilities.
  const { data: componentPlayability } = useFactionComponentPlayability(
    active.discordId ?? null,
    componentOpen || canComponentAction,
  );
  const componentChoices = collectComponentActions(activePlayerData, []).map((choice) => {
    if (choice.kind !== "ability" || choice.unavailable) return choice;
    const row = componentPlayability?.find(
      (r) => r.kind === "ability" && r.component_id === choice.id,
    );
    return row && !row.playable
      ? { ...choice, unavailable: row.reason ?? "Not playable now" }
      : choice;
  });
  const forgeShown = (forgeOptions ?? []).filter((opt) => opt.owned + opt.wildcards > 0);
  // Czy cokolwiek da się teraz zagrać (wyczerpane/zablokowane/purge się nie liczą).
  const hasUsableComponent =
    componentChoices.some((choice) => !choice.unavailable) ||
    forgeShown.some((opt) => opt.reason === null && opt.fragments.length > 0) ||
    (freeAbilities ?? []).some((ability) => ability.usable);

  // `run` lives above the early return: the T-0425 shortcuts need it there.

  // Przejście fazy jest AUTOMATYCZNE (T-0276): gracz nie ma przycisku „Next phase"
  // (wcześniej widział go mówca). God-Mode zachowuje swój „Skip phase" niżej.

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
        data-status-phase={statusInSteps || undefined}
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
                  canPlay={canStrategicAction && !card.exhausted}
                  busy={busy}
                  onPlay={() =>
                    run(() => playStrategyCard(active.discordId, card.initiative))
                  }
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
                  disabled={busy || !isAction || !canActivate}
                  onClick={() => toggleActivateMode()}
                  title={
                    windowOpen
                      ? "Wait — every player must decide on the secondary first"
                      : hasPassed
                        ? "You already passed this action phase"
                        : !hasActionLeft
                          ? "You already acted this turn — End turn instead"
                          : activateMode
                            ? "Now click a system on the map to activate it"
                            : "Activate a system (tactical action): click, then pick a system"
                  }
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
                disabled={
                  busy || !isAction || hasPassed || bonusAction || tookAction || !canPass ||
                  turnBlockers.pass !== null
                }
                onClick={() => setConfirmingPass(true)}
                title={
                  turnBlockers.pass ??
                  (hasPassed || bonusAction
                    ? "You already passed — hand over with End turn"
                    : tookAction
                      ? "You already acted this turn — End turn instead"
                      : canPass
                        ? "Pass, then End turn to hand over"
                        : "Play your Strategy Card before passing.")
                }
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
                disabled={busy || !canComponentAction || !hasUsableComponent}
                onClick={() => setComponentOpen(true)}
                title={
                  windowOpen
                    ? "Wait — every player must decide on the secondary first"
                    : hasPassed
                      ? "You already passed this action phase"
                      : !hasActionLeft
                        ? "You already acted this turn — End turn instead"
                        : !hasUsableComponent
                          ? "No component with an action is ready (action cards: drag from your hand)"
                          : "Play a component ability (relic, tech, leader, faction ability…)"
                }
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
                disabled={busy || !isAction}
                onClick={() => setTransactionOpen(true)}
                title="Sit down at the trading table: a transaction with a neighbor or debt tokens with anyone"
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
                  disabled={busy || !canEndTurn}
                  onClick={() => run(() => endTurn())}
                  title={
                    turnBlockers.endTurn ??
                    (windowOpen
                      ? "Wait — every player must decide on the secondary first"
                      : inTacticalAction
                        ? "End the tactical action and hand over (blocked while a combat or invasion is unresolved)"
                        : hasPassed
                          ? "You passed — end your turn to hand over"
                          : tookAction
                            ? "End your turn to hand over"
                            : "Take an action or pass before ending your turn")
                  }
                >
                  <IconPlayerTrackNextFilled size={16} aria-hidden="true" />
                  <span>End turn</span>
                </button>
              )}
              {/* Thunder's Edge expedition (RULES.md 50) - at the END of the turn (after the last
                  action or after passing), one slice per turn. Under End turn; visible while any
                  slice is still free. */}
              {hasFreeExpedition && (
                <button
                  type="button"
                  className={buttonClass("default", "sm", styles.row, styles.transaction)}
                  style={{ "--d": "210ms" } as CSSProperties}
                  disabled={busy || !canExpedition}
                  onClick={() => setExpeditionOpen(true)}
                  title={
                    windowOpen && !turnEndWindowOpen
                      ? "Wait — every player must decide on the secondary first"
                      : inTacticalAction
                        ? "Finish your tactical action first — an expedition is done at the end of your turn"
                        : canExpedition
                          ? "Claim a slice of the expedition token (end of your turn, one per turn)"
                          : "An expedition is done at the END of your turn — after your last action or after you pass"
                  }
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
          {isStatus && !statusInSteps && (
            <button
              type="button"
              className={buttonClass("primary", "lg", styles.row)}
              style={{ "--d": "0ms" } as CSSProperties}
              disabled={busy}
              onClick={() => run(() => phaseStep())}
              title="Finish your Status step and pass to the next player"
            >
              <IconPlayerTrackNextFilled size={16} aria-hidden="true" />
              <span>Next player</span>
            </button>
          )}

          {/* Faza AGENDA: „Pass" KOŃCZY część gracza (reakcja/głos), „Next player"
              tylko przewija wskaźnik bez kończenia kogokolwiek. Oba BEZ player_id —
              backend adresuje swojego aktywnego gracza. */}
          {isAgenda && !agendaInSteps && (
            <>
              <button
                type="button"
                className={buttonClass("default", "md", styles.row, styles.pass)}
                style={{ "--d": "0ms" } as CSSProperties}
                disabled={busy}
                onClick={() => run(() => phaseStep())}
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
                onClick={() => run(() => nextPlayer())}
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
              onClick={() => setTransactionOpen(true)}
              title="Trade with any player: one transaction with each player during each agenda"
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
                <span>{`Turn - ${turnPlayerName}`}</span>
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

      {/* MODAL potwierdzenia pasa — osobny overlay, żeby panel akcji NIE zmieniał
          rozmiaru (spójny, stabilny UI). Pas jest „jak akcja", ale nie kończy tury. */}
      <AppModal
        opened={confirmingPass}
        onClose={() => setConfirmingPass(false)}
        title="Pass this round?"
        size={420}
      >
        <Stack gap="md">
          <Text size="sm">
            Passing ends your turns for this Action Phase. You can still resolve
            other players' strategy card secondaries. You still have to hand over
            this turn with <b>End turn</b> afterwards.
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
              leftSection={<IconHandStop size={16} />}
              {...tutorialTarget(TUTORIAL_TARGETS.passConfirm)}
              onClick={() =>
                run(() => passTurn().finally(() => setConfirmingPass(false)))
              }
            >
              Yes, pass
            </Button>
          </Group>
        </Stack>
      </AppModal>

      {usingTech && active.discordId && (
        <TechnologyUseModal
          key={usingTech.id}
          techId={usingTech.id}
          techName={usingTech.name}
          playerId={active.discordId}
          onClose={() => setUsingTech(null)}
          onDone={() => setUsingTech(null)}
        />
      )}

      {usingFaction && active.discordId && (
        <FactionComponentUseModal
          key={`${usingFaction.kind}:${usingFaction.id}`}
          kind={usingFaction.kind}
          componentId={usingFaction.id}
          name={usingFaction.name}
          playerId={active.discordId}
          onClose={() => setUsingFaction(null)}
          onDone={() => setUsingFaction(null)}
        />
      )}
      {usingLegendary && active.discordId && (
        <LegendaryUseModal
          key={usingLegendary.id}
          planetId={usingLegendary.id}
          abilityName={usingLegendary.name}
          playerId={active.discordId}
          onClose={() => setUsingLegendary(null)}
          onDone={() => setUsingLegendary(null)}
        />
      )}

      {playingCard && active.discordId && (
        <ActionCardPlayModal
          key={`${playingCard.kind}:${playingCard.id}`}
          kind={playingCard.kind === "relic" ? "relic" : "card"}
          cardId={playingCard.id}
          cardName={playingCard.name}
          playerId={active.discordId}
          onClose={() => setPlayingCard(null)}
          onPlayed={() => setPlayingCard(null)}
        />
      )}

      {expeditionOpen && (
        <ExpeditionModal
          opened
          onClose={() => setExpeditionOpen(false)}
          gameId={gameId}
          playerId={active.discordId ?? null}
        />
      )}

      {/* MODAL transakcji (RULES.md 47.1b) — montowany tylko, gdy otwarty, by hooki ręki
          (usePlayerHand) nie odpytywały backendu przez cały czas. Gracz = ten przy ekranie
          (do stołu może usiąść każda strona); wpis ``playerData`` niesie stan posiadania. */}
      {transactionOpen && tradingPlayerData && (
        <TransactionModal
          opened
          onClose={() => setTransactionOpen(false)}
          gameId={gameId}
          me={tradingPlayerData}
          players={(webData?.playerData ?? []).filter(
            (p) => p.faction && p.faction !== "neutral",
          )}
        />
      )}

      {/* MODAL akcji komponentu — „co zagrałeś?". Lista = karty akcji z oknem
          „Action" z ręki + opcja dla źródeł nie-kartowych (relikt/tech/zdolność).
          Wybór to tylko ADNOTACJA (component_id); efekt = oznaczenie akcji w turze
          (mechanika konkretnego komponentu dojdzie później — RULES.md 31.8). */}
      <AppModal
        floating
        opened={componentOpen}
        onClose={() => setComponentOpen(false)}
        title="Play a component action"
        size={440}
      >
        <Stack gap="md">
          <Text size="sm" c="dimmed">
            Pick what you're playing. Components open a form where you make the choices and
            the engine applies the effect. Action cards are played by dragging them from your
            hand.
          </Text>

          <div className={styles.compList} role="list">
            {componentChoices.map((choice) => {
              const Icon = COMPONENT_KIND_ICON[choice.kind];
              const infoKind = INFO_KIND[choice.kind];
              return (
                <div key={`${choice.kind}:${choice.id}`} className={styles.compRow}>
                <button
                  type="button"
                  role="listitem"
                  className={styles.compItem}
                  disabled={busy || !!choice.unavailable}
                  title={choice.unavailable}
                  onClick={() => {
                    // Karta akcji: formularz wyborów, efekt stosuje silnik (RULES.md 53).
                    // Relikt z „ACTION:" (RULES.md 59): ten sam formularz, relikt zostaje u gracza.
                    if (choice.kind === "action-card" || choice.kind === "relic") {
                      setComponentOpen(false);
                      setPlayingCard(choice);
                      return;
                    }
                    // Legendarna planeta (np. The Nucleus): formularz wyborów, silnik stosuje efekt.
                    if (choice.kind === "legendary") {
                      setComponentOpen(false);
                      setUsingLegendary({ id: choice.id, name: choice.name });
                      return;
                    }
                    // Lider / zdolność frakcji / przełom: formularz, koszt płaci silnik.
                    if (
                      choice.kind === "leader" ||
                      choice.kind === "ability" ||
                      choice.kind === "breakthrough"
                    ) {
                      setComponentOpen(false);
                      setUsingFaction({ kind: choice.kind, id: choice.id, name: choice.name });
                      return;
                    }
                    // Technologia: gracz wybiera cele w formularzu, silnik stosuje efekt.
                    if (choice.kind === "technology") {
                      setComponentOpen(false);
                      setUsingTech({ id: choice.id, name: choice.name });
                      return;
                    }
                    run(() =>
                      playComponentAction(active.discordId, choice.id).finally(
                        () => setComponentOpen(false),
                      ),
                    );
                  }}
                >
                  <Icon size={17} aria-hidden="true" />
                  <span className={styles.compItemName}>{choice.name}</span>
                  <small className={styles.compItemTag}>
                    {choice.unavailable
                      ? `${KIND_LABEL[choice.kind]} · ${choice.unavailable}`
                      : KIND_LABEL[choice.kind]}
                  </small>
                </button>
                <ComponentInfoButton
                  componentRef={{ kind: infoKind, id: choice.id }}
                  name={choice.name}
                />
                </div>
              );
            })}

            {/* Fragmenty reliktów -> relikt (RULES.md 59.7). Nieaktywne z powodem w podpowiedzi,
                gdy zestaw nie jest legalny (za mało fragmentów itd.). */}
            {forgeShown.map((opt) => {
                const ready = opt.reason === null && opt.fragments.length > 0;
                return (
                  <button
                    key={`fragments:${opt.kind}`}
                    type="button"
                    role="listitem"
                    className={styles.compItem}
                    disabled={busy || !ready}
                    title={
                      opt.reason ??
                      (opt.deckEmpty
                        ? "The relic deck is empty - you purge the fragments without gaining a relic."
                        : undefined)
                    }
                    onClick={() =>
                      run(async () => {
                        try {
                          await forgeRelic(active.discordId ?? "", opt.fragments);
                        } catch {
                          // powód 422 pokazuje baner (postRaw)
                        } finally {
                          setComponentOpen(false);
                        }
                      })
                    }
                  >
                    <IconDiamond size={17} aria-hidden="true" />
                    <span className={styles.compItemName}>
                      Purge {opt.needed} {opt.kind} fragments to gain a relic
                    </span>
                    <small className={styles.compItemTag}>
                      {opt.owned}
                      {opt.wildcards > 0 ? ` + ${opt.wildcards} unknown` : ""} / {opt.needed}
                    </small>
                  </button>
                );
              })}
          </div>

          {/* Zdolności technologii BEZ akcji (np. Psychoarchaeology) - nie zużywają akcji tury. */}
          {(freeAbilities ?? []).length > 0 && (
            <>
              <Text size="xs" c="dimmed">
                Technology abilities (not an action)
              </Text>
              <div className={styles.compList} role="list">
                {(freeAbilities ?? []).map((ability) => (
                  <div key={ability.tech_id} className={styles.compRow}>
                  <button
                    type="button"
                    role="listitem"
                    className={styles.compItem}
                    disabled={busy || !ability.usable}
                    title={ability.reason || undefined}
                    onClick={() => {
                      setComponentOpen(false);
                      setUsingTech({ id: ability.tech_id, name: ability.name });
                    }}
                  >
                    <IconSparkles size={17} aria-hidden="true" />
                    <span className={styles.compItemName}>{ability.name}</span>
                    <small className={styles.compItemTag}>
                      {ability.usable ? "Free" : ability.reason}
                    </small>
                  </button>
                  <ComponentInfoButton
                    componentRef={{ kind: "tech", id: ability.tech_id }}
                    name={ability.name}
                  />
                  </div>
                ))}
              </div>
            </>
          )}

          <Group justify="flex-end" gap="sm">
            <Button
              variant="default"
              disabled={busy}
              onClick={() => setComponentOpen(false)}
            >
              Cancel
            </Button>
          </Group>
        </Stack>
      </AppModal>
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
