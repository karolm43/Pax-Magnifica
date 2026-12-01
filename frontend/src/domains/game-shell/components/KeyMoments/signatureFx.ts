/**
 * Faction signature moments (RULES.md 64.5) - one recipe per PUBLIC component, keyed by the
 * component id the engine puts in an `ability_used` fact (`abilities:star_forge`,
 * `units:muaat_flagship`, `technologies:...`, `breakthroughs:...`, `leaders:<agent>`).
 *
 * Adding an animation = one entry here and one row in `docs/rules/R64.md` section 64.5;
 * `tests/test_signature_fx_guard.py` keeps the two in step. Hero ids are not here: a hero
 * has its own scene and board effect (`HERO_BOARD_FX`).
 *
 * Tiers (user decision 2026-12-01): `A` = a board effect with a light dim/sweep (ACTION and
 * rare components), `B` = a micro mark (no dim, at most ~1 s, never blocks the queue) for
 * anything that can fire most rounds. `short` in the settings plays A as B.
 */
import type { HeroFxRecipe } from "./heroBoardFx";

export type SignatureTier = "A" | "B";

export type SignatureFx = {
  tier: SignatureTier;
  recipe: HeroFxRecipe;
};

/**
 * Faction signature effects by component id. Empty until the faction blocks land (F1-F5);
 * the guard test compares this map with the table in RULES.md 64.5 in both directions.
 */
export const SIGNATURE_FX: Record<string, SignatureFx> = {};

/** The recipe for a component id, or `undefined` when that component has no animation. */
export function signatureRecipe(component: string): SignatureFx | undefined {
  return SIGNATURE_FX[component];
}
