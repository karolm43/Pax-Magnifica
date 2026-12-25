import { useCallback, useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { useBoardEditor, useStrategyCards } from "@/api/useBoardEditor";
import { useFactionComponentPlayability } from "@/api/useFactionComponents";
import { useGameState } from "@/api/useGameState";
import { usePlayerData } from "@/api/usePlayerData";
import { useForgeOptions } from "@/api/useRelics";
import { useTechnologyAbilities } from "@/api/useTechnology";
import { DEFAULT_GAME_ID } from "@/config";
import { useCanActivateSystem } from "@/domains/map/useCanActivateSystem";
import { useConfirmAndActivate } from "@/domains/map/useConfirmAndActivate";
import { useIsSpectator } from "@/domains/network/useIsSpectator";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useExpeditionPermission } from "@/domains/thunders-edge/useThundersEdge";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { useAppStore } from "@/state/appStore";
import { collectComponentActions } from "./componentActions";
import {
  asksPlayer,
  canExpedition as atEndOfTurnForExpedition,
  isTurnEndWindow,
  turnButtonBlockers,
  turnEndLabel,
} from "./expeditionButton";
import { useDeskPlayer } from "./useDeskPlayer";

/** The turn windows opened from the action buttons; `TurnDialogs` draws them. */
export type TurnDialog = "pass" | "component" | "expedition" | null;

/**
 * Everything the action buttons need, in one place: what the desk player may do now, why not, and
 * the calls. The wheel (desktop) and `TurnControls` (phone) only draw it. Mount it once: it also
 * consumes the map's activation requests and registers the End turn / Transaction shortcuts.
 */
export function useTurnActions() {
  const gameId = useParams<{ mapid: string }>().mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const { data: webData } = usePlayerData(gameId);
  const { data: cards } = useStrategyCards();
  const { playStrategyCard, passTurn, endTurn, playComponentAction, forgeRelic, nextPlayer, phaseStep } = useBoardEditor();
  const { data: networkMe } = useNetworkMe();
  const [busy, setBusy] = useState(false);
  const [dialog, setDialog] = useState<TurnDialog>(null);
  const activateMode = useAppStore((s) => s.activateMode);
  const toggleActivateMode = useAppStore((s) => s.toggleActivateMode);
  const activateRequest = useAppStore((s) => s.activateRequest);
  const clearActivateRequest = useAppStore((s) => s.clearActivateRequest);
  const confirmAndActivate = useConfirmAndActivate();
  // The transaction window's open state lives in the app store so that R toggles the same window (T-0425).
  const transactionOpen = useAppStore((s) => s.transactionOpen);
  const setTransactionOpen = useAppStore((s) => s.setTransactionOpen);
  const setTransactionAvailable = useAppStore((s) => s.setTransactionAvailable);
  const setEndTurnHandler = useAppStore((s) => s.setEndTurnHandler);
  const active = useDeskPlayer();
  const { canActivate } = useCanActivateSystem(active);
  const spectator = useIsSpectator();

  // A click on a system in the activation mode arrives here as a request. StrictMode runs mount
  // effects twice: handle each request object only once.
  const handledActivateRequest = useRef<typeof activateRequest>(null);
  useEffect(() => {
    if (spectator) return; // a spectator never consumes (or posts) an activation
    if (!activateRequest || handledActivateRequest.current === activateRequest) return;
    handledActivateRequest.current = activateRequest;
    const { position, x, y } = activateRequest;
    clearActivateRequest();
    if (activateMode) toggleActivateMode();
    void confirmAndActivate(position, x != null && y != null ? { x, y } : undefined);
  }, [spectator, activateRequest, activateMode, confirmAndActivate, clearActivateRequest, toggleActivateMode]);

  const run = useCallback(
    (fn: () => Promise<void>) => {
      if (busy) return;
      setBusy(true);
      void fn().finally(() => setBusy(false));
    },
    [busy],
  );

  const phase = gameState?.phase ?? "unknown";
  // Whose turn it is survives a pass (`activeTurnPlayer`); `active` goes dark for a passed player
  // while a secondary window is still open (RULES.md 31.4/31.6).
  const isTurnPlayer =
    active != null && gameState?.activeTurnPlayer != null && active.color === gameState.activeTurnPlayer;
  const inAction = phase === "action";
  const isAction = inAction && (isTurnPlayer || active?.active === true);
  // While a timing window is open (e.g. a secondary) the turn may not end (RULES.md 31.6).
  const windowOpen = gameState?.pendingWindow != null;
  // A protective pause or a card that waits for Sabotage (RULES.md 54.10, 53.6): public, the same words for everybody.
  const reactionOpen = gameState?.reactionPause != null || gameState?.heldPlay != null;
  // T-0863: the held end-of-turn window closes by itself and hands the turn over.
  const turnEndWindowOpen = isTurnEndWindow(gameState?.pendingWindow);
  // Puppets on a String: a passed player's extra action - still passed, yet acting.
  const bonusAction = active?.bonusAction === true;
  const hasPassed = active?.passed === true && !bonusAction;
  const tookAction = active?.tookActionThisTurn === true;
  // A forced end (Coup d'Etat) leaves took_action_this_turn false (T-0863).
  const turnEndedEarly = active?.turnEndedEarly === true;
  // Once the turn's end has begun, the same call only declines what is left of it (T-0881).
  const endLabel = turnEndLabel(turnEndedEarly);
  const myEffects = turnEndWindowOpen && asksPlayer(gameState?.pendingWindow, active?.discordId);
  const blockers = turnButtonBlockers({
    turnEndWindowOpen,
    turnEndedEarly,
    productionGrant: gameState?.productionGrant,
    pendingThundersEdge: gameState?.thundersEdge?.pendingPlacement === true,
  });
  const canEndTurn =
    isAction && (tookAction || hasPassed || turnEndedEarly) && !windowOpen && blockers.endTurn === null;
  // A transaction is no action: any moment of the own turn, and every agenda (RULES.md 47).
  const isAgenda = phase.startsWith("agenda");
  const canTransact = active != null && !busy && (isAction || isAgenda);

  useEffect(() => {
    setEndTurnHandler(canEndTurn ? () => run(() => endTurn()) : null);
    return () => setEndTurnHandler(null);
  }, [canEndTurn, run, endTurn, setEndTurnHandler]);
  useEffect(() => {
    setTransactionAvailable(canTransact);
  }, [canTransact, setTransactionAvailable]);
  useEffect(
    () => () => {
      setTransactionAvailable(false);
      setTransactionOpen(false);
    },
    [setTransactionAvailable, setTransactionOpen],
  );

  // Fleet Logistics gives two actions a turn; without the field (old snapshots) there is one.
  const hasActionLeft = active?.actionsLeft != null ? active.actionsLeft > 0 : !tookAction;
  const canAct = isAction && hasActionLeft && !hasPassed && !windowOpen;
  const asking = dialog === "component" || canAct;
  const deskId = active?.discordId ?? null;
  const { data: freeAbilities } = useTechnologyAbilities(deskId, asking);
  const { data: forgeOptions } = useForgeOptions(deskId, asking);
  // The engine's own blockers (e.g. Fabrication needs a relic fragment) grey out abilities.
  const { data: playability } = useFactionComponentPlayability(deskId, asking);

  const inTacticalAction = gameState?.activeSystem != null;
  // The turn's moment, known at once; the server then answers the rest (one expedition per turn).
  const atExpeditionMoment = active != null && atEndOfTurnForExpedition({
    isAction, hasPassed, tookAction, turnEndedEarly, actionsLeft: active.actionsLeft,
    inTacticalAction, windowOpen, turnEndWindowOpen,
  });
  const hasFreeExpedition = Object.values(webData?.expeditions ?? {}).some((slice) => slice.completedBy == null);
  const expedition = useExpeditionPermission(atExpeditionMoment && hasFreeExpedition, webData);
  const canExpedition = atExpeditionMoment && hasFreeExpedition && expedition.status === "allowed";

  if (!active) return null;

  const deskData = webData?.playerData?.find((p) => p.color === active.color);
  const components = collectComponentActions(deskData, []).map((choice) => {
    if (choice.kind !== "ability" || choice.unavailable) return choice;
    const row = playability?.find((r) => r.kind === "ability" && r.component_id === choice.id);
    return row && !row.playable ? { ...choice, unavailable: row.reason ?? "Not playable now" } : choice;
  });
  const forges = (forgeOptions ?? []).filter((opt) => opt.owned + opt.wildcards > 0);
  const hasUsableComponent =
    components.some((choice) => !choice.unavailable) ||
    forges.some((opt) => opt.reason === null && opt.fragments.length > 0) ||
    (freeAbilities ?? []).some((ability) => ability.usable);

  const myCards = (cards ?? []).filter((c) => c.picked_by === active.discordId);
  const canPassNow = myCards.length === 0 || myCards.some((c) => c.exhausted);
  const others = reactionOpen || gameState?.pendingWindow?.windowType === "REACTION"
    ? "Wait - a reaction window is open"
    : "Wait - every player must decide on the secondary first";
  const spent = hasPassed
    ? "You already passed this action phase"
    : !hasActionLeft
      ? turnEndedEarly && !tookAction
        ? `Your turn was ended - ${endLabel}`
        : `You already acted this turn - ${endLabel} instead`
      : null;

  const turnPlayer = webData?.playerData?.find((p) => p.color === gameState?.activeTurnPlayer);
  const turnPlayerName = getPlayerFactionDisplayName(turnPlayer ?? active);
  // Why no action can start now, the farthest cause first; null = one can.
  const notMyTurn = !inAction
    ? "Wait for the Action phase"
    : isAction ? null : turnPlayer ? `Wait - ${turnPlayerName} is taking a turn` : "It is not your turn";
  const offTurn = reactionOpen ? others : notMyTurn;
  const notNow = offTurn ?? (inTacticalAction
    ? "Finish your tactical action first"
    : turnEndWindowOpen ? blockers.pass : windowOpen ? others : spent);

  return {
    gameId, gameState, active, busy, run, dialog, setDialog, phase, inAction, isAction, isTurnPlayer, isAgenda,
    windowOpen, reactionOpen, turnEndWindowOpen, hasPassed, tookAction, inTacticalAction, activateMode, toggleActivateMode, canEndTurn, canPassNow, canAct, turnEndedEarly, endLabel, myEffects,
    myCards, components, forges, freeAbilities: freeAbilities ?? [],
    turnPlayerName,
    /** Phases opened by God-Mode have no step panel of their own: the old step buttons drive them. */
    looseStatus: phase.startsWith("status") && gameState?.status == null,
    looseAgenda: isAgenda && gameState?.agendaPhase == null,
    hasFreeExpedition,
    transactionOpen, setTransactionOpen,
    players: (webData?.playerData ?? []).filter((p) => p.faction && p.faction !== "neutral"),
    // The seat at this screen sits down at the trading table (RULES.md 47.1b).
    trader: (networkMe?.network ? webData?.playerData?.find((p) => p.discordId === networkMe.player_id) : undefined) ?? deskData,
    can: {
      activate: !busy && isAction && canActivate && !inTacticalAction,
      strategy: !busy && canAct,
      component: !busy && canAct && hasUsableComponent,
      transaction: canTransact,
      expedition: !busy && canExpedition,
      pass: !busy && isAction && !hasPassed && !bonusAction && !tookAction && canPassNow && blockers.pass === null,
      endTurn: !busy && canEndTurn,
    },
    why: {
      activate: notNow ?? (activateMode ? "Now click a system on the map to activate it" : "Activate a system (tactical action): click, then pick a system"),
      strategy: notNow ?? "Play your strategy card (your action for this turn)",
      component: notNow ?? (hasUsableComponent
        ? "Play a component ability (relic, tech, leader, faction ability...)"
        : "No component with an action is ready (action cards: drag from your hand)"),
      transaction: isAgenda
        ? "Trade with any player: one transaction with each player during each agenda"
        : inAction && notMyTurn ? notMyTurn
        : notMyTurn ? "Trade in your turns of the Action phase and during every agenda"
        : "Sit down at the trading table: a transaction with a neighbor or debt tokens with anyone",
      expedition: offTurn ?? (windowOpen && !turnEndWindowOpen
        ? others
        : inTacticalAction
          ? "Finish your tactical action first - an expedition is done at the end of your turn"
          : canExpedition
            ? "Claim a slice of the expedition token (end of your turn, one per turn)"
            : atExpeditionMoment
              ? expedition.reason
              : "An expedition is done at the END of your turn - after your last action or after you pass"),
      pass: offTurn ?? blockers.pass ?? (hasPassed || bonusAction
        ? `You already passed - hand over with ${endLabel}`
        : tookAction
          ? `You already acted this turn - ${endLabel} instead`
          : canPassNow ? "Pass, then End turn to hand over" : "Play your Strategy Card before passing."),
      endTurn: offTurn ?? blockers.endTurn ?? (turnEndWindowOpen
        ? myEffects ? "Use or decline your effects" : "Other players are using or declining their effects"
        : windowOpen
        ? others
        : inTacticalAction
          ? "End the tactical action and hand over (blocked while a combat or invasion is unresolved)"
          : canExpedition
            ? `${turnEndedEarly ? "Hand over" : "End your turn to hand over"}. Until then an expedition is possible, if you can pay for it`
          : turnEndedEarly
            ? "Hand over to the next player"
          : hasPassed
            ? "You passed - end your turn to hand over"
            : tookAction ? "End your turn to hand over" : "Take an action or pass before ending your turn"),
    },
    playStrategyCard: (initiative: number) => run(() => playStrategyCard(active.discordId, initiative)),
    pass: () => run(() => passTurn().finally(() => setDialog(null))),
    endTurn: () => run(() => endTurn()),
    playComponentAction, forgeRelic,
    // Both address the backend's own active player.
    phaseStep: () => run(() => phaseStep()),
    nextPlayer: () => run(() => nextPlayer()),
  };
}

export type TurnActions = NonNullable<ReturnType<typeof useTurnActions>>;
