import { useEffect, useLayoutEffect } from "react";

/** The height of the hand dock above the bottom edge, read by every window that sits over it. */
export const HAND_DOCK_CLEAR = "--hand-dock-clear";

function publish(dock: HTMLElement | null): void {
  const root = document.documentElement;
  if (!dock) {
    root.style.removeProperty(HAND_DOCK_CLEAR);
    return;
  }
  // One read: the dock stands on the bottom edge, so its top is what everything above needs.
  const top = dock.getBoundingClientRect().top;
  const value = `${Math.max(0, Math.round(window.innerHeight - top))}px`;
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
 */
export function useHandDockClear(dock: HTMLElement | null, open: boolean): void {
  useLayoutEffect(() => publish(dock), [dock, open]);

  useEffect(() => {
    const root = document.documentElement;
    if (!dock) return;
    // The observer reports after layout: the value is never the one of an older frame.
    const observer =
      typeof ResizeObserver === "undefined" ? null : new ResizeObserver(() => publish(dock));
    observer?.observe(dock);
    const onResize = () => publish(dock);
    window.addEventListener("resize", onResize);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", onResize);
      root.style.removeProperty(HAND_DOCK_CLEAR);
    };
  }, [dock]);
}
