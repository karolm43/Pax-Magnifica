import { useLayoutEffect, type RefObject } from "react";

/**
 * What the strip gives up when the tab bar has no room, one step at a time. The command pools
 * (T / F / S) and the trade goods are never on the list: they stay on every tab and width.
 */
export const STRIP_DROPS = ["optimal", "labels", "ships", "fragments", "help", "total"] as const;

/** Hides as little as needed (`data-hide`, read by the CSS) for `bar` to fit in `available` px. */
export function fitStrip(bar: HTMLElement, available: number): void {
  for (let dropped = 0; dropped <= STRIP_DROPS.length; dropped += 1) {
    const hide = STRIP_DROPS.slice(0, dropped).join(" ");
    if (bar.dataset.hide !== hide) bar.dataset.hide = hide;
    if (bar.offsetWidth <= available) return;
  }
}

/**
 * Keeps the strip fitted: once when it mounts, then only when a real size changes — the room it
 * stands in or the strip's own content. Refitting on every render measured the page in the middle
 * of unrelated work (a battle volley, T-0061); the strip changes width only when one of its
 * numbers or the room does, and both are observed.
 */
export function useFitStrip(
  slot: RefObject<HTMLElement | null>,
  bar: RefObject<HTMLElement | null>,
  enabled: boolean,
) {
  useLayoutEffect(() => {
    const room = slot.current;
    const strip = bar.current;
    if (!enabled || !room || !strip) return;
    // The observer reports after layout but before paint: fitting there is seen in the same
    // frame. A fit changes the strip's width, which the observer reports once more with the
    // settled value (the second fit keeps that value and the loop ends).
    fitStrip(strip, room.clientWidth);
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(() => fitStrip(strip, room.clientWidth));
    observer.observe(room);
    observer.observe(strip);
    return () => observer.disconnect();
  }, [slot, bar, enabled]);
}
