import { loadStoredChoice } from "@/utils/localStorageSettings";
import {
  clientRectToLayoutRect,
  layoutViewportSize,
} from "@/utils/layoutViewport";

export function initialRailOpen() {
  const choice = loadStoredChoice("ti4_activity_rail", ["true", "false"]);
  // Layout width (T-0703, T-0706): at 2560x1440 with the ~1.083 automatic scale
  // the layout is ~2364 wide, and that is the width the player sees.
  return choice === null ? typeof window !== "undefined" && layoutViewportSize().width >= 1440 : choice === "true";
}

/** The Activity & History glass width in layout px (CSS `--activity-w`), 0 when closed. */
export function activityRailWidth(): number {
  if (typeof document === "undefined") return 0;
  if (document.querySelector("[data-fullscreen-overlay]")) return 0;
  const rail = document.querySelector<HTMLElement>("[data-activity-rail]");
  if (!rail) return 0;
  return clientRectToLayoutRect(rail.getBoundingClientRect()).width;
}

/** The horizontal map band left of the Activity glass, in layout px. */
export type MapBand = {
  left: number;
  right: number;
  width: number;
  centre: number;
};

export function mapBand(areaWidth: number, activityWidth: number): MapBand {
  const width = Math.max(0, areaWidth - Math.max(0, activityWidth));
  return { left: 0, right: width, width, centre: width / 2 };
}

/** Widest board that still clears the edges of `band` by `clearance` on both sides. */
export function fitBoardWidth(band: MapBand, clearance: number): number {
  return Math.max(0, band.width - clearance * 2);
}

/** Scroll left that centres a board of `paintedWidth * zoom` in `band`. */
export function fitBoardScrollLeft(
  band: MapBand,
  paintedWidth: number,
  zoom: number,
  clearance: number,
): number {
  return Math.max(0, clearance + (paintedWidth * zoom) / 2 - band.centre);
}
