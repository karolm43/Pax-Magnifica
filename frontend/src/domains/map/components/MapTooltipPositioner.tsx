import {
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from "react";
import { Box, type BoxProps } from "@/ds";
import { useAppStore } from "@/state/appStore";
import { getBrowserZoomScale } from "@/utils/zoom";
import { clientRectToLayoutRect, clientToLayoutPx } from "@/utils/layoutViewport";
import { decisionZoneOverlaps } from "@/hooks/useDecisionZone";
import {
  getMapLayoutConfig,
  mapCoordsToScreen,
  type MapLayout,
} from "./mapLayout";

type Coords = { x: number; y: number };
type TooltipPlacement = "top" | "bottom";

/** Gap kept between a tooltip and the edge of the visible screen. */
const VIEWPORT_EDGE_GAP = 4;

/**
 * Horizontal nudge that brings a box back inside the visible screen. Measured
 * against the visual viewport, which is the part of the page a pinch-zoomed
 * phone is actually showing.
 */
function shiftIntoVisualViewport(left: number, right: number): number {
  // Layout px throughout (T-0703): inputs are layout rect edges, the visual
  // viewport bounds are converted, and the shift feeds a layout transform.
  const viewport = window.visualViewport;
  const offsetLeft = clientToLayoutPx(viewport?.offsetLeft ?? 0);
  const minX = offsetLeft + VIEWPORT_EDGE_GAP;
  const maxX =
    offsetLeft +
    clientToLayoutPx(viewport?.width ?? window.innerWidth) -
    VIEWPORT_EDGE_GAP;

  if (left < minX) return Math.round(minX - left);
  if (right > maxX) return Math.round(Math.max(maxX - right, minX - left));
  return 0;
}

function findClippingContainer(element: HTMLElement | null): HTMLElement | null {
  let current = element?.parentElement ?? null;

  while (current) {
    const computedStyle = window.getComputedStyle(current);
    const overflow = `${computedStyle.overflow} ${computedStyle.overflowX} ${computedStyle.overflowY}`;

    if (/(auto|scroll|overlay)/.test(overflow) && current !== document.body) {
      return current;
    }

    current = current.parentElement;
  }

  return null;
}

type MapTooltipPositionerProps = {
  coords: Coords | null | undefined;
  mapPadding?: number;
  mapZoom?: number;
  mapLayout?: MapLayout;
  offsetY?: number;
  zIndexVar?: string;
  applyBrowserScale?: boolean;
  pointerEvents?: CSSProperties["pointerEvents"];
  /**
   * Dymek nie wchodzi na okno decyzji (`data-decision-zone`, U3): zamiast leżeć na formularzu
   * (np. Sling Relay nad Mecatol Rex) chowa się, póki kursor jest przy tym oknie.
   */
  yieldToDecisions?: boolean;
  children?: ReactNode;
} & Omit<BoxProps, "children">;

export function MapTooltipPositioner({
  coords,
  mapPadding,
  mapZoom,
  mapLayout = "panels",
  offsetY = 25,
  zIndexVar = "var(--z-map-tooltip)",
  applyBrowserScale = false,
  pointerEvents = "none",
  yieldToDecisions = true,
  children,
  style,
  ...rest
}: MapTooltipPositionerProps) {
  const storeZoom = useAppStore((state) => state.zoomLevel);
  const zoom = mapZoom ?? storeZoom;
  const boxRef = useRef<HTMLDivElement | null>(null);
  const [placement, setPlacement] = useState<TooltipPlacement>("top");
  const [shiftX, setShiftX] = useState(0);
  const [blocked, setBlocked] = useState(false);

  const resolvedPadding =
    mapPadding ?? getMapLayoutConfig(mapLayout).mapPadding;
  /* Board coordinates are already the ones the map paints at (a viewer turn
     moves tile positions, not the picture), so the anchor needs no extra turn. */
  const screen = coords
    ? mapCoordsToScreen(coords, zoom, resolvedPadding)
    : null;
  const screenX = screen?.x ?? null;
  const screenY = screen?.y ?? null;

  useLayoutEffect(() => {
    if (!boxRef.current || screenY === null) return;

    const container = findClippingContainer(boxRef.current);
    if (!container) {
      setPlacement("top");
      return;
    }

    // Layout px (T-0703): `screenY` below is a layout coordinate.
    const rect = clientRectToLayoutRect(boxRef.current.getBoundingClientRect());
    const containerRect = clientRectToLayoutRect(container.getBoundingClientRect());
    const overflowTop = rect.top < containerRect.top + 8;
    const overflowBottom = rect.bottom > containerRect.bottom - 8;

    if (overflowTop && !overflowBottom) {
      setPlacement("bottom");
      return;
    }

    if (overflowBottom && !overflowTop) {
      setPlacement("top");
      return;
    }

    const containerMidY = containerRect.top + containerRect.height / 2;
    setPlacement(screenY > containerMidY ? "top" : "bottom");
  }, [offsetY, screenY]);

  useLayoutEffect(() => {
    if (!boxRef.current || screenX === null) return;
    const rect = clientRectToLayoutRect(boxRef.current.getBoundingClientRect());
    setShiftX(shiftIntoVisualViewport(rect.left - shiftX, rect.right - shiftX));
  }, [screenX, screenY, placement, shiftX]);

  useLayoutEffect(() => {
    if (!yieldToDecisions || !boxRef.current || screenX === null) {
      setBlocked(false);
      return;
    }
    setBlocked(decisionZoneOverlaps(boxRef.current.getBoundingClientRect()));
  }, [yieldToDecisions, screenX, screenY, placement, shiftX]);

  if (!screen) return null;

  const { x, y } = screen;

  const browserScale = applyBrowserScale ? getBrowserZoomScale() : null;
  const transformBase = `translateX(${shiftX}px) ${
    placement === "top" ? "translate(-50%, -100%)" : "translate(-50%, 0%)"
  }`;
  const transform =
    browserScale != null
      ? `${transformBase} scale(${browserScale ? 1 / browserScale : 1})`
      : transformBase;
  /* Shrink toward the anchor, so a counter-scaled card stays next to the thing
     it describes instead of drifting off by the size it lost. */
  const scaleOrigin = placement === "top" ? "center bottom" : "center top";

  const top = placement === "top" ? `${y - offsetY}px` : `${y + offsetY}px`;

  return (
    <Box
      ref={boxRef}
      {...rest}
      style={{
        position: "absolute",
        left: `${x}px`,
        top,
        zIndex: zIndexVar,
        pointerEvents,
        visibility: blocked ? "hidden" : undefined,
        transform,
        transformOrigin: applyBrowserScale ? scaleOrigin : undefined,
        ...style,
      }}
    >
      {children}
    </Box>
  );
}
