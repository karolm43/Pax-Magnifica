import { useLayoutEffect, useState } from "react";

/**
 * A "blocking scene" (T-0490, PT-03): a full-screen moment that must finish before any
 * strategy primary/secondary window paints over it - an unfinished exploration
 * ("Done exploring" still to click) or a relic reveal (OK still to click). The scene
 * marks its own root with `data-blocking-scene`; Co-located windows read the DOM (the
 * `useOtherWindowOpen` pattern in `DecisionColumn`) instead of sharing state across
 * domains, so a scene and a strategy window never need to know about each other.
 */
export const BLOCKING_SCENE_SELECTOR = "[data-blocking-scene]";

/** Whether any blocking scene is currently in the DOM (kept live). */
export function useBlockingSceneOpen(): boolean {
  const [open, setOpen] = useState(
    () => typeof document !== "undefined" && document.querySelector(BLOCKING_SCENE_SELECTOR) !== null,
  );
  useLayoutEffect(() => {
    const check = () => setOpen(document.querySelector(BLOCKING_SCENE_SELECTOR) !== null);
    check();
    const observer = new MutationObserver(check);
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["data-blocking-scene"],
    });
    return () => observer.disconnect();
  }, []);
  return open;
}
