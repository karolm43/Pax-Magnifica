import { playBattleSound } from "../battleSound";
import { dreadnoughtDeath } from "./DreadnoughtDeath";
import { flagshipDeath } from "./FlagshipDeath";
import { heavyDeathClassOf, type HeavyDeathClass, type HeavyDeathRecipe } from "./heavyDeath";
import { tyrantDeath } from "./TyrantDeath";
import { warSunDeath } from "./WarSunDeath";

export { heavyDeathClassOf, type HeavyDeathClass, type HeavyDeathRecipe } from "./heavyDeath";

/**
 * Heavy-death registry (T-0173): one entry per class, each from its own file. `null` = not built
 * yet, the class keeps the shared death (T-0180 the PAX relic Tyrant's Lament).
 */
export const HEAVY_DEATHS: Readonly<Record<HeavyDeathClass, HeavyDeathRecipe | null>> = {
  dreadnought: dreadnoughtDeath,
  warsun: warSunDeath,
  flagship: flagshipDeath,
  tyrant: tyrantDeath,
};

/** The heavy-death recipe this unit dies with, or `null` for the shared flash-and-gone. */
export function heavyDeathOf(
  asyncId: string,
): { kind: HeavyDeathClass; recipe: HeavyDeathRecipe } | null {
  const kind = heavyDeathClassOf(asyncId);
  const recipe = kind ? HEAVY_DEATHS[kind] : null;
  return kind && recipe ? { kind, recipe } : null;
}

/** Schedules a recipe's sounds (offset = the unit's `dieDelay`); returns a function that cancels them. */
export function scheduleHeavyDeathSounds(
  recipe: HeavyDeathRecipe,
  pan: number,
  offset = 0,
): () => void {
  const timers = recipe.sounds.map((cue) =>
    window.setTimeout(
      () => playBattleSound(cue.sound, { pan, heavy: true, gain: cue.gain }),
      cue.at + offset,
    ),
  );
  return () => timers.forEach((t) => window.clearTimeout(t));
}
