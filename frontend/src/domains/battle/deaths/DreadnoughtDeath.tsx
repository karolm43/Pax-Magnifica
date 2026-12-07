import type { CSSProperties } from "react";
import type { HeavyDeathLayersProps, HeavyDeathRecipe } from "./heavyDeath";
import styles from "./DreadnoughtDeath.module.css";

/**
 * Dreadnought death (T-0173; every dreadnought look, the Super Dreadnought and the Exotrireme too).
 * Source of the motif: the user's brief of 2026-12-07 - "small explosions, then the reactor blows,
 * nothing after it, but something before the main explosion" - and the dreadnought as the line's
 * armoured heavy hull: it does not pop, it fails section by section.
 *
 * Timeline (ms after `dying`, + `dieDelay`):
 *  1100-1860  four small hull blasts walk from the bow and stern in towards the middle; the sprite
 *             darkens and shudders a little (`.dying` sprite strain);
 *  1450-1860  the reactor charges: a hot core grows in the middle of the hull;
 *  1860       the reactor goes: the hull flares out (`--death-hull-at`), one fireball bigger than
 *             the shared death, a white core flash and one shock ring;
 *  2450       the ring is gone - empty space (= `DYING_MS`). No smoke, no debris, no wreck.
 */

/** Hull blasts: `along` -1..1 = stern..bow (mirrored per side in CSS), `across` -1..1, `k` = order. */
export const DREADNOUGHT_BLASTS = [
  { along: 0.78, across: -0.25 },
  { along: -0.7, across: 0.3 },
  { along: 0.38, across: 0.35 },
  { along: -0.24, across: -0.3 },
] as const;

/** Small per-ship offset (-max..max) so two dreadnoughts never blow the same pattern. */
function wobble(id: string, salt: number, max: number): number {
  let h = salt * 2654435761;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0;
  return ((h % 1000) / 1000 - 0.5) * 2 * max;
}

function DreadnoughtLayers({ shipId }: HeavyDeathLayersProps) {
  return (
    <>
      {DREADNOUGHT_BLASTS.map((b, k) => (
        <span
          key={k}
          className={styles.hullBlast}
          data-dn-blast={k + 1}
          aria-hidden="true"
          style={
            {
              "--k": k,
              "--along": (b.along + wobble(shipId, 500 + k, 0.08)).toFixed(3),
              "--across": (b.across + wobble(shipId, 540 + k, 0.12)).toFixed(3),
            } as CSSProperties
          }
        />
      ))}
      <span className={styles.reactorCharge} data-dn-charge="" aria-hidden="true" />
      <span className={styles.reactor} data-dn-reactor="" aria-hidden="true" />
    </>
  );
}

export const dreadnoughtDeath: HeavyDeathRecipe = {
  shipClass: styles.dying,
  Layers: DreadnoughtLayers,
  sounds: [
    { at: 1100, sound: "explosion", gain: 0.32 },
    { at: 1460, sound: "explosion", gain: 0.28 },
    { at: 1860, sound: "explosionHeavy", gain: 0.95 },
  ],
  endMs: 2450,
};
