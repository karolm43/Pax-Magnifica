import { useLayoutEffect, type RefObject } from "react";

/**
 * What the strip gives up when the tab bar has no room, one step at a time. The command pools
 * (T / F / S) and the trade goods are never on the list: they stay on every tab and width.
 */
export const STRIP_DROPS = ["optimal", "labels", "ships", "fragments", "help", "total"] as const;

/** Hides as little as needed (`data-hide`, read by the CSS) for `bar` to fit in `available` px. */
export function fitStrip(bar: HTMLElement, available: number): void {
  for (let dropped = 0; dropped <= STRIP_DROPS.length; dropped += 1) {
    bar.dataset.hide = STRIP_DROPS.slice(0, dropped).join(" ");
    if (bar.offsetWidth <= available) return;
  }
}

/** Keeps the strip fitted: on every render, on a new window size and when a neighbour changes. */
export function useFitStrip(
  slot: RefObject<HTMLElement | null>,
  bar: RefObject<HTMLElement | null>,
  enabled: boolean,
) {
  // No dependency list on purpose: any new number can make the strip wider.
  useLayoutEffect(() => {
    if (enabled && slot.current && bar.current) fitStrip(bar.current, slot.current.clientWidth);
  });
  useLayoutEffect(() => {
    const room = slot.current;
    if (!enabled || !room || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(() => {
      if (bar.current) fitStrip(bar.current, room.clientWidth);
    });
    observer.observe(room);
    return () => observer.disconnect();
  }, [slot, bar, enabled]);
}
