import type { HeavyDeathRecipe } from "./heavyDeath";

/**
 * War sun death - slot for T-0174. `null` = the war sun still dies with the shared flash-and-gone
 * (T-0165, `.explosion` + `.chain` in `BattleOverlay.module.css`).
 *
 * To fill it: write the layers and `.dying` in `WarSunDeath.module.css`, then export a
 * `HeavyDeathRecipe` here (see `DreadnoughtDeath.tsx` and the contract in `heavyDeath.ts`). Nothing
 * else needs to change - `deaths/index.ts` already registers this file. Mind the Prototype War Sun
 * corona/cinders (`.ship[data-dying][data-proto] .corona` in `BattleOverlay.module.css`).
 */
export const warSunDeath: HeavyDeathRecipe | null = null;
