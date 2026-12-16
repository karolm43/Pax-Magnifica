import { useLayoutEffect, useState } from "react";

/**
 * A covering production panel: the granted-production frame marks itself with
 * `data-covering-window` only while it is actually visible on screen (hidden to its
 * "Open production" pill it drops the marker). Pending windows read the DOM the same way
 * `useBlockingSceneOpen` reads `[data-blocking-scene]` (T-0490), so the signal needs no
 * prop chain through the shell.
 */
export const COVERING_WINDOW_SELECTOR = "[data-covering-window]";

/** Whether a visible covering production panel is currently in the DOM (kept live). */
export function useCoveringWindowOpen(): boolean {
  const [open, setOpen] = useState(
    () =>
      typeof document !== "undefined" &&
      document.querySelector(COVERING_WINDOW_SELECTOR) !== null,
  );

  useLayoutEffect(() => {
    const check = () => setOpen(document.querySelector(COVERING_WINDOW_SELECTOR) !== null);
    check();
    const observer = new MutationObserver(check);
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["data-covering-window"],
    });
    return () => observer.disconnect();
  }, []);

  return open;
}
