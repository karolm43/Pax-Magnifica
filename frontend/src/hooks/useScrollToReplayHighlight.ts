import { useEffect, type RefObject } from "react";
import { activityRailWidth, mapBand } from "@/state/activityRail";
import { useMapReplay } from "@/state/useGameContext";
import { clientToLayoutPx, layoutToClientPx } from "@/utils/layoutViewport";

const VIEWPORT_MARGIN = 80;

/** Centers an off-screen replay focus without disturbing an in-view map. */
export function useScrollToReplayHighlight(
  mapContainerRef: RefObject<HTMLDivElement | null>,
) {
  const replay = useMapReplay();

  useEffect(() => {
    const container = mapContainerRef.current;
    const position = replay.active ? replay.focusPosition : undefined;
    if (!container || !position) return;

    const frame = window.requestAnimationFrame(() => {
      const tile = document.getElementById(`tile-${position}`);
      const tileVisual = tile?.querySelector<HTMLElement>(
        '[data-map-tile-visual="true"]',
      );
      if (!tileVisual || !container.contains(tileVisual)) return;

      const viewport = container.getBoundingClientRect();
      const target = tileVisual.getBoundingClientRect();
      // Layout px (T-0703, T-0762): centre in the map band left of the Activity
      // glass; rect diffs are client px, scrollLeft/Top are layout px.
      const band = mapBand(clientToLayoutPx(viewport.width), activityRailWidth());
      const bandRight = viewport.left + layoutToClientPx(band.width);
      const isVisible =
        target.left >= viewport.left + VIEWPORT_MARGIN &&
        target.right <= bandRight - VIEWPORT_MARGIN &&
        target.top >= viewport.top + VIEWPORT_MARGIN &&
        target.bottom <= viewport.bottom - VIEWPORT_MARGIN;
      if (isVisible) return;

      const targetCenterY = target.top + target.height / 2;
      const viewportCenterY = viewport.top + viewport.height / 2;
      container.scrollTo({
        left: Math.max(
          0,
          container.scrollLeft +
            clientToLayoutPx(target.left - viewport.left) +
            clientToLayoutPx(target.width) / 2 -
            band.centre,
        ),
        top: container.scrollTop + clientToLayoutPx(targetCenterY - viewportCenterY),
        behavior: "smooth",
      });
    });

    return () => window.cancelAnimationFrame(frame);
  }, [mapContainerRef, replay.active, replay.focusPosition, replay.key]);
}
