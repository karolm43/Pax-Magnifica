import { isSpaceStation } from "@/shared/ui/PlanetCard/planetCardModel";
import type { Planet } from "@/entities/data/types";

/**
 * The "Exhaust station: convert commodities" item of a planet card's context menu
 * (`R_space_stations` notes/6, `R_commodities` notes/4: "at any time").
 *
 * Only a space station the viewer CONTROLS can be exhausted for it; an exhausted station or an
 * empty commodity track leaves the item visible but disabled, so the reason is readable instead
 * of the action silently missing.
 */
export type StationConvertView = {
  /** The item belongs in this planet card's menu. */
  show: boolean;
  disabled: boolean;
  /** Why it cannot be used right now (null = usable). */
  reason: string | null;
};

export function stationConvertView(args: {
  planet: Planet | undefined;
  controlledBy: string | null;
  /** Identity key of the viewer's own seat (`playerData[].faction`). */
  viewerFaction: string | null;
  exhausted: boolean;
  /** The viewer's commodities (all of them are converted at once). */
  commodities: number;
}): StationConvertView {
  const hidden: StationConvertView = { show: false, disabled: true, reason: null };
  if (!args.planet || !isSpaceStation(args.planet)) return hidden;
  if (args.viewerFaction === null || args.controlledBy !== args.viewerFaction) {
    return hidden;
  }
  if (args.exhausted) {
    return {
      show: true,
      disabled: true,
      reason: "The station is exhausted - ready it first.",
    };
  }
  if (args.commodities <= 0) {
    return { show: true, disabled: true, reason: "No commodities to convert." };
  }
  return { show: true, disabled: false, reason: null };
}
