import type { CSSProperties } from "react";
import type { HeavyDeathLayersProps, HeavyDeathRecipe } from "./heavyDeath";
import styles from "./FlagshipDeath.module.css";

/**
 * Flagship death (T-0175) - one shared death for every faction's flagship, the only flagship
 * animation there is (scope rule, docs/ANIMATIONS.md). Source of the motif: the user's brief of
 * 2026-12-07 (T-0173 `## Context`: "small explosions, then the main blast, nothing after it, but
 * something before the main explosion", each heavy class a different death) and the flagship as the
 * fleet's command ship: it does not burst like a reactor, it breaks along its spine - bulkheads
 * fail one after another from the engines forward and the bridge goes last. Faction-neutral palette.
 *
 * Timeline (ms after `dying`, + `dieDelay`):
 *  1100-2000  five bulkheads vent across the hull, stern to bow, 130 ms apart; a fire seam grows
 *             along the keel behind them (1100-1950); the hull darkens and settles a little;
 *  1720-2040  the bridge flashes white at the bow - the last thing before the break;
 *  1950       the hull flares out (`--death-hull-at`) in one blast stretched along the keel, a white
 *             core and one flattened shock ring;
 *  2450       the ring is gone - empty space (= `DYING_MS`). No smoke, no debris, no wreck.
 */

/** Bulkheads in firing order: `along` -1..1 = stern..bow (mirrored per side in CSS), `across` small. */
export const FLAGSHIP_VENTS = [
  { along: -0.82, across: 0.2 },
  { along: -0.42, across: -0.25 },
  { along: -0.02, across: 0.22 },
  { along: 0.36, across: -0.2 },
  { along: 0.64, across: 0.15 },
] as const;

/** Small per-ship offset (-max..max) so two flagships never vent the same pattern. */
function wobble(id: string, salt: number, max: number): number {
  let h = salt * 2654435761;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0;
  return ((h % 1000) / 1000 - 0.5) * 2 * max;
}

function FlagshipLayers({ shipId }: HeavyDeathLayersProps) {
  return (
    <>
      <span className={styles.seam} data-fs-seam="" aria-hidden="true" />
      {FLAGSHIP_VENTS.map((v, k) => (
        <span
          key={k}
          className={styles.vent}
          data-fs-vent={k + 1}
          aria-hidden="true"
          style={
            {
              "--k": k,
              "--along": (v.along + wobble(shipId, 700 + k, 0.06)).toFixed(3),
              "--across": (v.across + wobble(shipId, 740 + k, 0.1)).toFixed(3),
            } as CSSProperties
          }
        />
      ))}
      <span className={styles.bridge} data-fs-bridge="" aria-hidden="true" />
      <span className={styles.mainBlast} data-fs-blast="" aria-hidden="true" />
    </>
  );
}

export const flagshipDeath: HeavyDeathRecipe = {
  shipClass: styles.dying,
  Layers: FlagshipLayers,
  sounds: [
    { at: 1100, sound: "explosion", gain: 0.24 },
    { at: 1360, sound: "explosion", gain: 0.24 },
    { at: 1720, sound: "explosion", gain: 0.34 },
    { at: 1950, sound: "explosionHeavy", gain: 1 },
  ],
  endMs: 2450,
};
