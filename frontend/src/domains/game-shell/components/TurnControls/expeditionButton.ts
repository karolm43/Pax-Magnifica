/**
 * Whether the "Expedition" button (Thunder's Edge, RULES.md 50) is enabled.
 *
 * Mirror of the backend gate ``expeditions.expedition_block_reason`` (``R_expedition`` notes/2,
 * 5.1): an expedition happens at the END of the turn - after the turn's last action (both, with
 * Fleet Logistics) or after passing - and never during a tactical action. The engine decides in
 * the end (422 with a reason), but the button must not tempt the player in the middle of an
 * action.
 *
 * Since T-0863 the expedition is an option of the held end-of-turn window, so the open
 * ``TURN/END`` REACTION window does NOT block it (``turnEndWindowOpen``); any other window does.
 */
export type ExpeditionButtonState = {
  /** Action phase, and it is the turn of the desk player. */
  isAction: boolean;
  /** The player already passed in this action phase (a pass is not the end of the turn, RULES.md 31.5). */
  hasPassed: boolean;
  /** The player took an action this turn (RULES.md 31.7). */
  tookAction: boolean;
  /** The turn was ended by an effect / the held end-of-turn window (T-0863): a forced end
   * (Coup d'Etat) can leave ``tookAction`` false while End turn/Expedition still work. */
  turnEndedEarly?: boolean;
  /** ``player.actionsLeft`` from web-data; missing field = an old snapshot (one action per turn). */
  actionsLeft?: number;
  /** A tactical action is running (``gameState.activeSystem``) - its end is not the turn's end. */
  inTacticalAction: boolean;
  /** A timing window is open (strategy card secondary etc.) - the players decide first. */
  windowOpen: boolean;
  /** The open window is the held end-of-turn (``TURN/END``) window - the expedition is one of
   * its options, so it stays enabled (T-0863). */
  turnEndWindowOpen?: boolean;
};

/** The held end-of-turn window (T-0863): the open ``TURN/END`` REACTION window. One helper
 * shared by both turn panels (TurnControls, GameStatePanel) - it decides the hidden End Turn
 * button, the enabled expedition and the disabled Pass. */
export function isTurnEndWindow(
  window:
    | { windowType?: string; context?: Record<string, string | number> | null }
    | null
    | undefined,
): boolean {
  return (
    window?.windowType === "REACTION" &&
    window.context?.event === "turn" &&
    window.context?.moment === "end"
  );
}

/** Whether an open window asks this player now; an unknown responder is nobody (T-0881). */
export function asksPlayer(
  window: { currentResponderId?: string | null } | null | undefined,
  playerId: string | null | undefined,
): boolean {
  return playerId != null && window?.currentResponderId === playerId;
}

/** The button that hands the turn over: "Finish turn" once the end of the turn has begun (T-0881). */
export function turnEndLabel(turnEndedEarly: boolean): string {
  return turnEndedEarly ? "Finish turn" : "End turn";
}

export function canExpedition(state: ExpeditionButtonState): boolean {
  if (
    !state.isAction ||
    (state.windowOpen && !state.turnEndWindowOpen) ||
    state.inTacticalAction
  )
    return false;
  // Exactly like the backend: ``actions_left == 0`` (after a pass too) or the action is still owed.
  const hasActionLeft =
    state.actionsLeft != null ? state.actionsLeft > 0 : !state.tookAction;
  return (
    state.hasPassed ||
    state.turnEndedEarly === true ||
    (state.tookAction && !hasActionLeft)
  );
}

/** Inputs both turn panels share for their blocked button states (T-0863 closing fix). */
export type TurnButtonBlockerState = {
  /** The held ``TURN/END`` REACTION window is open: Pass and End turn are unavailable. */
  turnEndWindowOpen?: boolean;
  /** The turn was ended by an effect / the held end-of-turn window (core refuses Pass). */
  turnEndedEarly?: boolean;
  /** A pending production decision (core waits for it before the turn can end). */
  productionGrant?: { system: string; source: string } | null;
  /** Thunder's Edge is waiting to be placed (core refuses End turn until it is placed). */
  pendingThundersEdge?: boolean;
};

export type TurnButtonBlockers = {
  /** Tooltip when Pass is refused by core, else null. */
  pass: string | null;
  /** Tooltip when End turn is refused by core, else null. */
  endTurn: string | null;
};

/**
 * ONE blocker helper shared by ``TurnControls`` and ``GameStatePanel.PhaseControls`` so both
 * panels disable Pass / End turn for the states core refuses and say what to finish.
 */
export function turnButtonBlockers(state: TurnButtonBlockerState): TurnButtonBlockers {
  const pass =
    state.turnEndWindowOpen === true
      ? "The end-of-turn window is open — resolve its options first"
      : state.turnEndedEarly === true
        ? "The turn has ended — resolve its end-of-turn options instead of passing"
        : null;
  const endTurn =
    state.productionGrant != null
      ? "Finish the production decision first."
      : state.pendingThundersEdge === true
        ? "Place Thunder's Edge first."
        : null;
  return { pass, endTurn };
}
