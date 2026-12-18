import { useEffect, useLayoutEffect } from "react";
import {
  UI_SCALE_EVENT,
  clientToLayoutPx,
  layoutViewportSize,
} from "@/utils/layoutViewport";

/** The height of the hand dock above the bottom edge, read by every window that sits over it. */
export const HAND_DOCK_CLEAR = "--hand-dock-clear";

/**
 * The one fallback every consumer of ``--hand-dock-clear`` uses while no dock publishes a height
 * (T-0520): the folded dock bar (48 px bar + border). Consumers write
 * ``var(--hand-dock-clear, 54px)`` - never a per-component guess (the dice toast used 84 px).
 */
export const HAND_DOCK_CLEAR_FALLBACK_PX = 54;

function publish(dock: HTMLElement | null): void {
  const root = document.documentElement;
  if (!dock) {
    root.style.removeProperty(HAND_DOCK_CLEAR);
    return;
  }
  // One read: the dock stands on the bottom edge, so its top is what everything above needs.
  // Layout px (T-0703): rect and innerHeight are client px, the CSS var is layout px.
  const rect = dock.getBoundingClientRect();
  // T-0708: a hidden ancestor (`hidden` tab panel) leaves the dock in the DOM with an all-zero
  // rect; a `fixed` element's offsetParent is null even when visible, so the rect is the signal.
  // Publishing the viewport height then squashes floating windows to their floor.
  const value =
    rect.width === 0 && rect.height === 0
      ? "0px"
      : `${Math.max(0, Math.round(layoutViewportSize().height - clientToLayoutPx(rect.top)))}px`;
  if (root.style.getPropertyValue(HAND_DOCK_CLEAR) === value) return;
  root.style.setProperty(HAND_DOCK_CLEAR, value);
}

/**
 * Publishes the height of the hand dock as `--hand-dock-clear` on <html>.
 *
 * It is written in the same commit that lays the dock out (`open` is a dependency of the layout
 * effect), because the windows above it are positioned from it: a value one frame behind made the
 * status panel move into the place the dock had just left, the dock's own coverage check saw the
 * panel there and folded the dock, the next frame wrote the folded height back, the panel moved
 * away and the dock unfolded - 49 / 101 px every other frame at 1366 x 768 (T-0061).
 *
 * A size change inside the dock (another tab, a longer name, a font that arrives) comes with no
 * commit of this hook: a `ResizeObserver` keeps the variable true for it.
 *
 * The layout effect therefore runs on EVERY commit of the dock (no dependency list besides the
 * node): a tab switch, the hand-limit row or a forge row changes the dock's height inside a commit
 * that neither ``open`` nor a resize reports, and an observer-only update would land a frame late,
 * after the windows above the dock had already been laid out against the old height (T-0520).
 * ``publish`` writes only on a change, so the per-commit read stays one rect read.
 */
export function useHandDockClear(dock: HTMLElement | null, open: boolean): void {
  void open;
  useLayoutEffect(() => publish(dock));

  useEffect(() => {
    const root = document.documentElement;
    if (!dock) return;
    // The observer reports after layout: the value is never the one of an older frame.
    const observer =
      typeof ResizeObserver === "undefined" ? null : new ResizeObserver(() => publish(dock));
    observer?.observe(dock);
    const onResize = () => publish(dock);
    window.addEventListener("resize", onResize);
    window.addEventListener(UI_SCALE_EVENT, onResize);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", onResize);
      window.removeEventListener(UI_SCALE_EVENT, onResize);
      root.style.removeProperty(HAND_DOCK_CLEAR);
    };
  }, [dock]);
}
