import { clientRectToLayoutRect } from "@/utils/layoutViewport";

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
