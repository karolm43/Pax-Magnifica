/**
 * Whether the "Expedition" button (Thunder's Edge, RULES.md 50) is enabled.
 *
 * Mirror of the backend gate ``expeditions.expedition_block_reason`` (``R_expedition`` notes/2,
 * 5.1): an expedition happens at the END of the turn - after the turn's last action (both, with
 * Fleet Logistics) or after passing - and never during a tactical action. The engine decides in
 * the end (422 with a reason), but the button must not tempt the player in the middle of an
 * action.
 */
export type ExpeditionButtonState = {
  /** Action phase, and it is the turn of the desk player. */
  isAction: boolean;
  /** The player already passed in this action phase (a pass is not the end of the turn, RULES.md 31.5). */
  hasPassed: boolean;
  /** The player took an action this turn (RULES.md 31.7). */
  tookAction: boolean;
  /** ``player.actionsLeft`` from web-data; missing field = an old snapshot (one action per turn). */
  actionsLeft?: number;
  /** A tactical action is running (``gameState.activeSystem``) - its end is not the turn's end. */
  inTacticalAction: boolean;
  /** A timing window is open (strategy card secondary etc.) - the players decide first. */
  windowOpen: boolean;
};

export function canExpedition(state: ExpeditionButtonState): boolean {
  if (!state.isAction || state.windowOpen || state.inTacticalAction) return false;
  // Exactly like the backend: ``actions_left == 0`` (after a pass too) or the action is still owed.
  const hasActionLeft =
    state.actionsLeft != null ? state.actionsLeft > 0 : !state.tookAction;
  return state.hasPassed || (state.tookAction && !hasActionLeft);
}
