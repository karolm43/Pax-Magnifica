import type { CSSProperties } from "react";
import { forgeStartMs, type DockForge as DockForgePlan } from "@/entities/replay/dockForges";
import classes from "./DockForge.module.css";

/** How many parts each look draws (I / II): welds, debris specks, plasma rails. */
const PARTS = {
  ffac: { 1: 3, 2: 5 },
  tear: { 1: 4, 2: 7 },
  helios: { 1: 2, 2: 4 },
} as const;

/**
 * The production moment of a U1 faction space dock (T-0143, rule U1: motion only), drawn on the
 * dock while the units it produced appear. Motifs from `entities/lore/cardLore.ts`:
 * - Floating Factory (Saar): arc welds stutter around the hull and sparks fall ("Welded from
 *   stripped freighter hulls"); II adds the molten glow of the "ore smelters" under it.
 * - Dimensional Tear (Cabal): a jagged violet wound opens above it, its rim swirling and pulling
 *   debris specks in ("A jagged violet wound ... pulling loose orbital debris into its swirling
 *   rim"); II is wider and bleeds violet haze ("Violet haze bled from the widening wound").
 * - 4X41C "Helios" (Bastion): plasma gantry rails light up and a plasma bead cycles along them
 *   ("keeps its plasma gantries cycling"); II doubles the rails ("redundant plasma conduits") and
 *   its shield pylons flare ("shrapnel peppered the shield pylons").
 * Map replay layer only; reduced motion hides it (the whole replay layer is skipped too). The
 * replay runs until the forge ends (`FORGE_MS`, `forgesEndMs` in the replay plan): keep those
 * numbers in step with the CSS durations.
 */
export function DockForge({ forge }: { forge: DockForgePlan }) {
  const [kind, levelText] = forge.look.split(":") as [keyof typeof PARTS, string];
  const level = levelText === "2" ? 2 : 1;
  const parts = Array.from({ length: PARTS[kind][level] }, (_, k) => k);
  const style = {
    left: forge.x,
    top: forge.y,
    "--forge-delay": `${forgeStartMs(forge)}ms`,
    "--n": parts.length,
  } as CSSProperties;
  return (
    <span className={classes.forge} data-dock={forge.look} data-dock-forge="" style={style}>
      {kind === "ffac" && (
        <>
          {level === 2 && <span className={classes.smelter} />}
          {parts.map((k) => (
            <span key={k} className={classes.weld} style={{ "--k": k } as CSSProperties} />
          ))}
        </>
      )}
      {kind === "tear" && (
        <>
          {level === 2 && <span className={classes.haze} />}
          <span className={classes.rim} />
          <span className={classes.wound} />
          {parts.map((k) => (
            <span key={k} className={classes.debris} style={{ "--k": k } as CSSProperties} />
          ))}
        </>
      )}
      {kind === "helios" && (
        <>
          {parts.map((k) => (
            <span key={k} className={classes.rail} style={{ "--k": k } as CSSProperties}>
              <span className={classes.bead} />
            </span>
          ))}
          {level === 2 && (
            <>
              <span className={classes.pylon} data-end="left" />
              <span className={classes.pylon} data-end="right" />
            </>
          )}
        </>
      )}
    </span>
  );
}
