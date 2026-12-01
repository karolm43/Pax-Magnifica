import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { useSettingsStore } from "@/state/appStore";
import {
  MOTION_QUERY,
  prefersReducedMotion,
  useMotionPolicy,
  useReducedMotion,
} from "./motionPolicy";

/**
 * Minimal `matchMedia` stub: one shared MediaQueryList so listeners registered on it
 * can be fired by {@link Stub.set}. jsdom has no `matchMedia` at all, so every test
 * here stubs it explicitly.
 */
function stubMatchMedia(initial: boolean) {
  const listeners = new Set<() => void>();
  const list = {
    matches: initial,
    media: MOTION_QUERY,
    onchange: null,
    addEventListener: (_type: string, listener: () => void) => listeners.add(listener),
    removeEventListener: (_type: string, listener: () => void) => listeners.delete(listener),
    dispatchEvent: () => true,
  };
  const original = window.matchMedia;
  window.matchMedia = (() => list) as unknown as typeof window.matchMedia;
  return {
    set(next: boolean) {
      list.matches = next;
      for (const listener of [...listeners]) listener();
    },
    restore() {
      listeners.clear();
      window.matchMedia = original;
    },
  };
}

const resetSettings = () => {
  useSettingsStore.getState().updateSettings({
    adminFastMode: false,
    factionFx: "full",
  });
};

afterEach(() => {
  act(() => resetSettings());
});

describe("motion policy", () => {
  it("reads the OS preference live", () => {
    const stub = stubMatchMedia(true);
    try {
      expect(prefersReducedMotion()).toBe(true);
      stub.set(false);
      expect(prefersReducedMotion()).toBe(false);
    } finally {
      stub.restore();
    }
  });

  it("is false where matchMedia does not exist (jsdom default)", () => {
    const original = window.matchMedia;
    // @ts-expect-error - deliberately removed, as in a bare jsdom environment.
    delete window.matchMedia;
    try {
      expect(prefersReducedMotion()).toBe(false);
    } finally {
      window.matchMedia = original;
    }
  });

  it("re-renders components when the preference changes", () => {
    const stub = stubMatchMedia(false);
    try {
      const { result } = renderHook(() => useReducedMotion());
      expect(result.current).toBe(false);
      act(() => stub.set(true));
      expect(result.current).toBe(true);
      act(() => stub.set(false));
      expect(result.current).toBe(false);
    } finally {
      stub.restore();
    }
  });

  it("reports the faction-animation setting and lets fast mode switch it off", () => {
    const stub = stubMatchMedia(false);
    try {
      const { result } = renderHook(() => useMotionPolicy());
      expect(result.current).toEqual({ reduced: false, fast: false, factionFx: "full" });

      act(() => useSettingsStore.getState().updateSettings({ factionFx: "short" }));
      expect(result.current.factionFx).toBe("short");

      act(() => useSettingsStore.getState().updateSettings({ adminFastMode: true }));
      expect(result.current).toEqual({ reduced: false, fast: true, factionFx: "off" });
    } finally {
      stub.restore();
    }
  });
});
