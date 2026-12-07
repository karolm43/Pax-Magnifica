import type { ComponentType } from "react";
import type { SoundName } from "../battleSound";

/**
 * Heavy-death scaffold (T-0173). A destroyed dreadnought, war sun or flagship can die with its own
 * recipe instead of the shared flash-and-gone of T-0165. Each class owns ONE pair of files -
 * `<Class>Death.tsx` + `<Class>Death.module.css` - and exports a `HeavyDeathRecipe` or `null`
 * (`null` = the class still falls back to today's death). `deaths/index.ts` is the only registry;
 * `BattleFleet` renders whatever recipe it finds and never knows a class by name.
 *
 * Timing contract (all ms after the unit is marked `dying`, before the per-unit stagger `dieDelay`):
 * - the bolts land at 1100 ms; nothing of the death shows before that;
 * - the hull is visible until `--death-hull-at` (set by the recipe's `shipClass`, default 1.1 s) and
 *   then flares out with the shared `unitFlashOut` (0.2 s, `BattleOverlay.module.css`);
 * - every layer of the recipe ends by `endMs` <= `DYING_MS` (2450): the unit is dropped then, so a
 *   layer still on screen would be cut. After the last layer nothing is left (no smoke, no wreck);
 * - every animated layer takes `--die-delay` into its delay, and the module stops them under
 *   `prefers-reduced-motion` (the shared rule already hides the hull there).
 * Tone (docs/ANIMATIONS.md): physical fire and light - no sparkle, no bounce, no rainbow.
 */

export type HeavyDeathClass =
  | "dreadnought"
  | "warsun"
  | "flagship"
  /** PAX relic Tyrant's Lament (T-0177): the fourth heavy death (T-0180 draws it). */
  | "tyrant";

/** The heavy-death class of a unit (any look of it: the Super Dreadnought is a dreadnought). */
export function heavyDeathClassOf(asyncId: string): HeavyDeathClass | null {
  if (asyncId === "dn") return "dreadnought";
  if (asyncId === "ws") return "warsun";
  if (asyncId === "fs") return "flagship";
  // The Tyrant's Lament (PAX relic) is a heavy hull with its own death, never a flagship (card text).
  if (asyncId === "tyrantslament") return "tyrant";
  return null;
}

/** One sound of the death, `at` ms after `dying` (the stagger is added when scheduled). */
export type DeathCue = { at: number; sound: SoundName; gain: number };

export type HeavyDeathLayersProps = {
  /** Instance id - for deterministic per-ship placement of the layers. */
  shipId: string;
};

export type HeavyDeathRecipe = {
  /** Module class put on the dying ship element: sets `--death-hull-at` and styles the sprite. */
  shipClass: string;
  /** The death's own layers, rendered inside the ship slot next to the hull. */
  Layers: ComponentType<HeavyDeathLayersProps>;
  /** Sounds (existing samples only); replace the single shared explosion sound. */
  sounds: readonly DeathCue[];
  /** When the last layer ends (ms after `dying`, no stagger); must be <= `DYING_MS`. */
  endMs: number;
};
