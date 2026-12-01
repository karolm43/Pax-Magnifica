/**
 * Faction signature animations (RULES.md 64.5) - a per-browser setting:
 *
 * - `full`  = every signature plays as designed (tier A with its dim and sweep),
 * - `short` = tier A plays as a quick mark without dimming the board,
 * - `off`   = signatures are skipped; hero scenes are unaffected.
 *
 * Lives in its own module so the settings store can own the type without importing
 * the motion hooks (which read that store).
 */
export type FactionFxLevel = "full" | "short" | "off";

export const FACTION_FX_LEVELS: readonly FactionFxLevel[] = ["full", "short", "off"];
