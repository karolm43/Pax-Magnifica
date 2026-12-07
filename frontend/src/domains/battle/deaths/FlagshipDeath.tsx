import type { HeavyDeathRecipe } from "./heavyDeath";

/**
 * Flagship death - slot for T-0175. `null` = the flagship still dies with the shared flash-and-gone
 * (T-0165, `.explosion` + `.chain` in `BattleOverlay.module.css`).
 *
 * To fill it: write the layers and `.dying` in `FlagshipDeath.module.css`, then export a
 * `HeavyDeathRecipe` here (see `DreadnoughtDeath.tsx` and the contract in `heavyDeath.ts`). Nothing
 * else needs to change - `deaths/index.ts` already registers this file.
 */
export const flagshipDeath: HeavyDeathRecipe | null = null;
