import type { CSSProperties } from "react";
import { engineLengthFactor } from "@/shared/ui/Unit/engines";
import { dockLookOf, type FactionUnit } from "@/shared/ui/Unit/factionUnit";
import { getUnitSprite } from "@/shared/ui/Unit/unitSprites";
import classes from "./FlightEngines.module.css";

/** Dock art without a measurable sprite falls back to the map dock size. */
const FALLBACK_SIZE = 43;
/** Rim of the dock ring from its centre, as a fraction of the sprite size. */
const RIM = 0.4;

/**
 * Nozzles across the trailing rim (fraction of the sprite size) and their flame length (fraction
 * of the sprite size, before `engineLengthFactor`). Lore (`entities/lore/cardLore.ts`):
 * I "propelled by salvaged thrusters" - two mismatched burners, one sputtering;
 * II "Massive maneuvering thrusters ignited along the lower ring" - five even, long burners.
 */
const NOZZLES: Record<1 | 2, { off: number; length: number }[]> = {
  1: [
    { off: -0.16, length: 0.42 },
    { off: 0.12, length: 0.26 },
  ],
  2: [-0.3, -0.15, 0, 0.15, 0.3].map((off) => ({ off, length: 0.5 })),
};

/**
 * Thrusters of a Floating Factory (Saar) flying on the map (T-0143, rule U1: motion only). A space
 * dock is not a ship, so it keeps its upright art and `FlightEngines` has no nozzles for it: the
 * burners sit on the rim that trails the course (`courseDeg`) instead of on a rotated stern.
 * Burn timing as the ship engines: `[data-thrust]` on routed live flights, else the CSS burn for
 * `--map-flight-duration`. Reduced motion hides the group (`.engines` rule).
 */
export function DockThrusters({
  colorAlias,
  x,
  y,
  zIndex,
  courseDeg,
  throttled = false,
  factionUnit,
}: {
  colorAlias: string;
  x: number;
  y: number;
  zIndex: number;
  /** Direction of travel on the map (degrees, screen axes: 0 = east, 90 = south). */
  courseDeg: number;
  throttled?: boolean;
  factionUnit: FactionUnit | null;
}) {
  const look = dockLookOf(factionUnit);
  if (!look?.startsWith("ffac") || !factionUnit) return null;
  const sprite = getUnitSprite(colorAlias, "sd");
  const size = sprite ? Math.min(sprite.width, sprite.height) : FALLBACK_SIZE;
  const factor = engineLengthFactor(factionUnit);
  const thrust = throttled ? { "data-thrust": "" } : {};
  return (
    <span
      className={`${classes.engines} ${classes.dockEngines} ${throttled ? classes.throttled : ""}`}
      aria-hidden="true"
      data-dock={look}
      style={{ left: x, top: y, zIndex, "--trail": `${courseDeg + 180}deg` } as CSSProperties}
    >
      {factionUnit.level === 2 && (
        // II: asteroid gravel dragged along in its wake ("dragging ... out of the asteroid belt").
        <span
          {...thrust}
          data-dock-gravel=""
          className={classes.gravel}
          style={{ left: size * RIM, top: -size * 0.4, width: size * 1.6, height: size * 0.8 }}
        />
      )}
      {NOZZLES[factionUnit.level].map(({ off, length }, index) => (
        <span
          key={index}
          {...thrust}
          className={classes.nozzle}
          data-dock-nozzle={index}
          style={{
            // On the ring: the further across, the less far back the rim is.
            left: size * Math.sqrt(Math.max(0, RIM * RIM - off * off)),
            top: off * size - 3,
            width: size * length * factor * 2.6,
            height: 6,
          }}
        >
          <span className={classes.flame} style={{ animationDelay: `${index * -0.13}s` }} />
        </span>
      ))}
    </span>
  );
}
