import { useEffect, useLayoutEffect, useRef, type RefObject } from "react";

/** The scroll place where the board stands centred: the middle of the horizontal travel. */
export const scrollMiddle = (area: HTMLElement) => (area.scrollWidth - area.clientWidth) / 2;

/**
 * Keeps the board's place against the middle of the window (T-0867): it starts centred, a zoom step
 * from the buttons or keys holds the point in the middle, and a resized window keeps the same view.
 * A wheel zoom has its own anchor under the pointer (`useWheelZoom`) and is left alone.
 */
export function useBoardCentre(
  areaRef: RefObject<HTMLElement | null>,
  zoom: number,
  travel: string,
  enabled: boolean,
) {
  /** How far the view stands from the centre, for the zoom and window width it was read at. */
  const view = useRef({ offset: 0, zoom, width: 0 });

  useLayoutEffect(() => {
    const area = areaRef.current;
    if (!area || !enabled || area.clientWidth === 0) return;
    const before = view.current;
    // `useWheelZoom` runs first and marks the view it has placed.
    if (area.dataset.zoomAnchored !== undefined) delete area.dataset.zoomAnchored;
    else area.scrollLeft = scrollMiddle(area) + before.offset * (zoom / before.zoom);
    view.current = { offset: area.scrollLeft - scrollMiddle(area), zoom, width: area.clientWidth };
  }, [areaRef, zoom, travel, enabled]);

  useEffect(() => {
    const area = areaRef.current;
    if (!area || !enabled) return;
    const onScroll = () => {
      // A new width moves the middle first; the observer below puts the view back.
      if (area.clientWidth === view.current.width) view.current.offset = area.scrollLeft - scrollMiddle(area);
    };
    area.addEventListener("scroll", onScroll, { passive: true });
    const observer =
      typeof ResizeObserver === "undefined"
        ? null
        : new ResizeObserver(() => {
            if (area.clientWidth === 0 || area.clientWidth === view.current.width) return;
            area.scrollLeft = scrollMiddle(area) + view.current.offset;
            view.current.width = area.clientWidth;
          });
    observer?.observe(area);
    return () => {
      area.removeEventListener("scroll", onScroll);
      observer?.disconnect();
    };
  }, [areaRef, enabled]);
}
