import { useCallback, useEffect, useRef, useState } from "react";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";

/**
 * State and transition control for paywall-blurred lore blocks (Bentor intelligence report).
 * Clicking `toggle` plays a short authorization delay before clearing the blur, or swaps
 * immediately under `prefers-reduced-motion`.
 */
export function useLoreUnlock(durationMs = 750) {
  const [unlocked, setUnlocked] = useState(false);
  const [authorizing, setAuthorizing] = useState(false);
  const timer = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (timer.current !== null) window.clearTimeout(timer.current);
    },
    [],
  );

  const toggle = useCallback(() => {
    if (authorizing) return;
    if (unlocked) {
      setUnlocked(false);
      return;
    }
    if (prefersReducedMotion()) {
      setUnlocked(true);
      return;
    }
    setAuthorizing(true);
    timer.current = window.setTimeout(() => {
      setAuthorizing(false);
      setUnlocked(true);
      timer.current = null;
    }, durationMs);
  }, [authorizing, unlocked, durationMs]);

  return { unlocked, authorizing, toggle };
}
