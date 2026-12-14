import { useLayoutEffect, useRef, useState } from "react";

/**
 * A "blocking scene" (T-0490, PT-03): a full-screen moment that must finish before any
 * strategy primary/secondary window paints over it - an unfinished exploration
 * ("Done exploring" still to click) or a relic reveal (OK still to click). The scene
 * marks its own root with `data-blocking-scene`; Co-located windows read the DOM (the
 * `useOtherWindowOpen` pattern in `DecisionColumn`) instead of sharing state across
 * domains, so a scene and a strategy window never need to know about each other.
 *
 * Focus (T-0515): a scene steals or strands keyboard focus - an auto-focused scene
 * button, or focus landing on `<body>` when the focused scene element unmounts. While
 * this hook is mounted it tracks the last element focused OUTSIDE any blocking scene
 * (`focusin`, plus the element focused at mount - the fallback for a hook that mounts
 * while a scene is already up, e.g. the `awaitingMapPick` marker was never observed by
 * this instance). When the scene closes, that element is re-focused if it is still in
 * the DOM and focus was actually lost (body / gone), so keyboard players land where
 * they were instead of having to click first.
 */
export const BLOCKING_SCENE_SELECTOR = "[data-blocking-scene]";

/** True when focus has nowhere useful to be: nothing focused, or the focused node is gone. */
function focusLost(): boolean {
  const active = document.activeElement;
  return active === null || active === document.body || !active.isConnected;
}

/** Whether any blocking scene is currently in the DOM (kept live). */
export function useBlockingSceneOpen(): boolean {
  const [open, setOpen] = useState(
    () => typeof document !== "undefined" && document.querySelector(BLOCKING_SCENE_SELECTOR) !== null,
  );
  /** Last element focused outside a blocking scene; restored when the scene closes. */
  const remembered = useRef<HTMLElement | null>(null);
  const wasOpen = useRef(open);

  useLayoutEffect(() => {
    // Fallback capture: whatever had focus when this instance mounted counts, even if
    // the scene (its marker) was already up and this instance never saw it open.
    const boot = document.activeElement;
    if (boot instanceof HTMLElement && !boot.closest(BLOCKING_SCENE_SELECTOR)) {
      remembered.current = boot;
    }
    const onFocusIn = (event: FocusEvent) => {
      const target = event.target;
      if (target instanceof HTMLElement && !target.closest(BLOCKING_SCENE_SELECTOR)) {
        remembered.current = target;
      }
    };
    document.addEventListener("focusin", onFocusIn);
    return () => document.removeEventListener("focusin", onFocusIn);
  }, []);

  // Restore after the commit that un-hides the waiting windows: focusing an element
  // inside a still-`hidden` wrapper would be refused by the browser.
  useLayoutEffect(() => {
    if (wasOpen.current && !open) {
      const el = remembered.current;
      if (el !== null && el.isConnected && focusLost()) el.focus();
    }
    wasOpen.current = open;
  }, [open]);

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
