import type { CSSProperties } from "react";
import type { HeavyDeathLayersProps, HeavyDeathRecipe } from "./heavyDeath";
import styles from "./WarSunDeath.module.css";

/**
 * War sun death (T-0174; the plain war sun and the Prototype War Sun I/II).
 * Source of the motif: the war sun is a moving star-fortress with a "containment core" at its heart
 * (Prototype War Sun II lore, "its containment core burning brighter and faster",
 * `entities/lore/cardLore.ts`; `docs/ANIMATIONS_LORE.md` `units:muaat_warsun`) and the user's brief of
 * 2026-12-07 (T-0173 `## Context`: something before the main explosion, then nothing). A dreadnought
 * fails section by section from the outside in; a war sun fails from the inside out - the core
 * loses containment, its light leaks out through the seams of the sphere, the core pulls everything
 * in (implosion) and then lets go in one shell of light. No hull blasts, no shake: it is too heavy.
 *
 * Timeline (ms after `dying`, + `dieDelay`):
 *  1100-1980  the sprite heats from the inside (`.dying` sprite glow, no jolt); the Prototype War
 *             Sun corona falters - dims and flares unevenly - and is drawn into the core by 1980;
 *  1100-1980  five seams of white light open one after another from the core through the hull;
 *  1400-1820  the core destabilises: an uneven white-hot glow in the middle;
 *  1720-1980  implosion: a ring of light contracts onto the core;
 *  1980       the hull flares out (`--death-hull-at`); one shell of light bursts outward with a
 *             white core flash;
 *  2450       the shell is gone - empty space (= `DYING_MS`). No smoke, no debris, no wreck.
 */

/** Seams of light through the hull: `angle` in degrees (0 = towards the bow, mirrored per side). */
export const WAR_SUN_SEAMS = [
  { angle: -28, reach: 0.95 },
  { angle: 152, reach: 0.85 },
  { angle: 74, reach: 0.8 },
  { angle: -118, reach: 0.9 },
  { angle: 18, reach: 0.75 },
] as const;

/** Small per-ship offset (-max..max) so two war suns never crack the same pattern. */
function wobble(id: string, salt: number, max: number): number {
  let h = salt * 2654435761;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0;
  return ((h % 1000) / 1000 - 0.5) * 2 * max;
}

function WarSunLayers({ shipId }: HeavyDeathLayersProps) {
  return (
    <>
      {WAR_SUN_SEAMS.map((s, k) => (
        <span
          key={k}
          className={styles.seam}
          data-ws-seam={k + 1}
          aria-hidden="true"
          style={
            {
              "--k": k,
              "--angle": `${(s.angle + wobble(shipId, 700 + k, 12)).toFixed(1)}deg`,
              "--reach": (s.reach + wobble(shipId, 740 + k, 0.08)).toFixed(3),
            } as CSSProperties
          }
        />
      ))}
      <span className={styles.core} data-ws-core="" aria-hidden="true" />
      <span className={styles.implode} data-ws-implode="" aria-hidden="true" />
      <span className={styles.burst} data-ws-burst="" aria-hidden="true" />
    </>
  );
}

export const warSunDeath: HeavyDeathRecipe = {
  shipClass: styles.dying,
  Layers: WarSunLayers,
  sounds: [
    { at: 1100, sound: "impact", gain: 0.4 },
    { at: 1720, sound: "sunfire", gain: 0.35 },
    { at: 1980, sound: "explosionHeavy", gain: 1 },
  ],
  endMs: 2450,
};
