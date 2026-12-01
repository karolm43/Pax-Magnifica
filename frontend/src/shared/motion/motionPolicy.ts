/**
 * One place for "may this play?" questions: the operating system's reduced-motion
 * preference and the admin fast mode (a setting, this browser only). Anything that
 * animates asks here instead of calling `matchMedia` on its own.
 *
 * - inside effects and event handlers: `prefersReducedMotion()`
 * - inside components: `useReducedMotion()` or `useMotionPolicy()`
 */
import { useSyncExternalStore } from "react";

import { useSettingsStore } from "@/state/appStore";
import type { FactionFxLevel } from "./factionFx";

export { FACTION_FX_LEVELS, type FactionFxLevel } from "./factionFx";

/** Media query of the operating system's "reduce motion" setting. */
export const MOTION_QUERY = "(prefers-reduced-motion: reduce)";

function motionQuery(): MediaQueryList | null {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return null;
  }
  return window.matchMedia(MOTION_QUERY);
}

/** OS reduced-motion preference right now (`false` where `matchMedia` is missing, e.g. jsdom). */
export function prefersReducedMotion(): boolean {
  return motionQuery()?.matches === true;
}

function subscribeReducedMotion(onChange: () => void): () => void {
  const query = motionQuery();
  if (!query) return () => {};
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

/** Reactive {@link prefersReducedMotion} for components. */
export function useReducedMotion(): boolean {
  return useSyncExternalStore(subscribeReducedMotion, prefersReducedMotion, () => false);
}

export type MotionPolicy = {
  /** OS reduced-motion preference. */
  reduced: boolean;
  /** Admin fast mode: the whole presentation layer is skipped for testing. */
  fast: boolean;
  /** Effective faction-animation level (fast mode forces `off`). */
  factionFx: FactionFxLevel;
};

/** Everything a presentation component needs to know about motion, in one hook. */
export function useMotionPolicy(): MotionPolicy {
  const reduced = useReducedMotion();
  const fast = useSettingsStore((state) => state.settings.adminFastMode);
  const level = useSettingsStore((state) => state.settings.factionFx);
  return { reduced, fast, factionFx: fast ? "off" : level };
}
