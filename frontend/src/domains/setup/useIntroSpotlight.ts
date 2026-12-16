// Spotlight schedule for the game intro: from SPOTLIGHT_START_S each seated
// faction gets its own slot, then the schedule settles into the roster row.

import { useEffect, useState } from "react";
import { spotlightSeconds } from "./introDossier";

/** Seconds after the intro starts before the first spotlight appears. */
export const SPOTLIGHT_START_S = 3;

export interface IntroSpotlightState {
  /** Current spotlight index; `-1` before start, `n` after the last faction. */
  active: number;
  /** All slots are done; the roster can render. */
  settled: boolean;
}

/**
 * Drives the spotlight schedule with one-shot timeouts (cleaned up on unmount,
 * so React StrictMode's double mount does not double the schedule). Reduced
 * motion settles everything immediately with no spotlight.
 */
export function useIntroSpotlight(
  n: number,
  reduced: boolean,
  stopped = false,
): IntroSpotlightState {
  const [active, setActive] = useState(() => (reduced || n <= 0 ? n : -1));

  useEffect(() => {
    if (stopped) return;
    if (reduced || n <= 0) {
      setActive(n);
      return;
    }
    setActive(-1);
    const startMs = SPOTLIGHT_START_S * 1000;
    const slotMs = spotlightSeconds(n) * 1000;
    const timers: number[] = [];
    for (let i = 0; i < n; i += 1) {
      timers.push(window.setTimeout(() => setActive(i), startMs + i * slotMs));
    }
    timers.push(
      window.setTimeout(() => setActive(n), startMs + n * slotMs),
    );
    return () => {
      for (const timer of timers) window.clearTimeout(timer);
    };
  }, [n, reduced, stopped]);

  return { active, settled: active >= n };
}
