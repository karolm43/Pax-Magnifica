import type { HeavyDeathRecipe } from "./heavyDeath";
import styles from "./TyrantDeath.module.css";

/**
 * Tyrant's Lament death (T-0180; slot from T-0177). The fourth heavy death, and the only one that is
 * not an explosion. Source of the motif: the relic's own texts -
 * - flavour (`entities/data/relics.ts`, `absol_tyrantslament`): "has never responded to a hail, and
 *   fights under no banner. Wherever it appears, death rains. And then it is gone.";
 * - lore (`entities/lore/cardLore.ts`, `absol_tyrantslament`): "the same black silhouette dropping out
 *   of warp, silencing an orbital battery, and vanishing before pursuit can form";
 * - card text: "When this unit is removed or captured, purge this card" - nothing of it stays.
 * So it does not burn: it takes the hits in silence, goes dark, its aura is cut, and it leaves the
 * way it came - it folds back into warp through a slit that opens ahead of its bow and closes behind
 * it. Unlike the dreadnought (hull blasts + reactor fireball), the war sun (seams of light +
 * implosion + shell) and the flagship (vents along the keel + long blast): no fire, no blast, no
 * shock ring, one cold pale light, and the only death in which the hull moves.
 *
 * Timeline (ms after `dying`, + `dieDelay`):
 *  1100-1540  the hits land without fire; the hull goes dark to a black silhouette with a thin cold rim
 *             and settles back a hair, astern;
 *  1520-1640  the owner aura (`[data-relic-ring]`, T-0177/T-0178) snaps out - no banner any more;
 *  1500-1790  a thin vertical slit of pale light opens ahead of the bow;
 *  1850-2200  the hull stretches along its course from the stern into the slit and is gone into it
 *             (`--death-hull-at` 2.2 s, pips and tag with it); a bright course line runs from the
 *             hull into the slit (1900) and is drawn into it;
 *  2200-2450  the slit closes on itself - empty space at 2450 (= `DYING_MS`). No smoke, no wreck.
 */

/** One slit and one course line - nothing per-ship to vary, the relic is unique. */
function TyrantLayers() {
  return (
    <>
      <span className={styles.course} data-ty-course="" aria-hidden="true" />
      <span className={styles.rift} data-ty-rift="" aria-hidden="true" />
    </>
  );
}

export const tyrantDeath: HeavyDeathRecipe = {
  shipClass: styles.dying,
  Layers: TyrantLayers,
  sounds: [
    // The broadsides land on a silent hull: dull impacts, no explosion.
    { at: 1100, sound: "impact", gain: 0.38 },
    { at: 1260, sound: "impact", gain: 0.26 },
    // It leaves: the drive of a ship going out of the battle, no blast after it.
    { at: 1850, sound: "retreat", gain: 0.7 },
  ],
  endMs: 2450,
};
