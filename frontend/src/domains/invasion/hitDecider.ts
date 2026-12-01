/**
 * Who decides for hit groups outside combat (`R_neutral_units` notes/10.1).
 *
 * Neutral units are nobody's - there is no neutral player - so the SPEAKER makes every decision
 * for them, including which neutral units take the hits. The engine checks exactly that
 * (`neutral.decision_maker` + the `decider` argument of `space_cannon.assign_hits` /
 * `invasion.assign_bombard_hits`); the windows only let the Speaker's browser send the plan.
 */

/** Identity key of the neutral unit group (the engine's `NEUTRAL_PLAYER_ID`). */
export const NEUTRAL_KEY = "neutral";

/** Name of that group in the UI: units, not a player. */
export const NEUTRAL_LABEL = "Neutral units";

/** Colour used for the neutral group (printed neutral plastic is grey). */
export const NEUTRAL_COLOR = "gray";

/**
 * Identity key of whoever answers for the units of `key`: their owner, or the Speaker for the
 * neutral group. `speaker` is the Speaker's identity key (the state carries their colour).
 * Without a Speaker (setup) the neutral group keeps its own key - the engine then refuses.
 */
export function hitDecider(key: string, speaker: string | null): string {
  if (key !== NEUTRAL_KEY) return key;
  return speaker ?? NEUTRAL_KEY;
}

/** True when `decider` is the speaker answering for the neutral units instead of an owner. */
export function decidesForNeutral(key: string, decider: string): boolean {
  return key === NEUTRAL_KEY && decider !== NEUTRAL_KEY;
}
