import { afterEach, beforeEach, describe, expect, it } from "vitest";
import {
  SET_PACKS,
  SOUND_SET_KEEPS_STORAGE_KEY,
  SOUND_SET_STORAGE_KEY,
  getSoundSet,
  getSoundSetKeeps,
  resolvedSoundSet,
  setSoundSet,
  setSoundSetKeep,
} from "./soundSets";

beforeEach(() => {
  localStorage.clear();
});

afterEach(() => {
  localStorage.clear();
});

describe("sound set store", () => {
  it("defaults to current and round-trips the active set in DEV", () => {
    expect(import.meta.env.DEV).toBe(true);
    expect(getSoundSet()).toBe("current");
    setSoundSet("c2");
    expect(localStorage.getItem(SOUND_SET_STORAGE_KEY)).toBe("c2");
    expect(getSoundSet()).toBe("c2");
    expect(SET_PACKS.c2).toBe("set-c2");
    setSoundSet("current");
    expect(getSoundSet()).toBe("current");
    expect(localStorage.getItem(SOUND_SET_STORAGE_KEY)).toBeNull();
  });

  it("ignores malformed stored values", () => {
    localStorage.setItem(SOUND_SET_STORAGE_KEY, "bogus");
    expect(getSoundSet()).toBe("current");
    localStorage.setItem(SOUND_SET_KEEPS_STORAGE_KEY, "not json");
    expect(getSoundSetKeeps()).toEqual({ ui: {}, battle: {} });
    localStorage.setItem(
      SOUND_SET_KEEPS_STORAGE_KEY,
      JSON.stringify({ ui: { click: "c1", hover: "current", turn: 42 }, battle: { laser: "c3" } }),
    );
    expect(getSoundSetKeeps()).toEqual({ ui: { click: "c1" }, battle: { laser: "c3" } });
  });

  it("per-role keep wins over the active set, and clearing it follows the set again", () => {
    setSoundSet("c1");
    expect(resolvedSoundSet("ui", "click")).toBe("c1");
    setSoundSetKeep("ui", "click", "c3");
    expect(resolvedSoundSet("ui", "click")).toBe("c3");
    expect(resolvedSoundSet("battle", "click")).toBe("c1");
    setSoundSetKeep("battle", "laser", "c2");
    expect(getSoundSetKeeps()).toEqual({ ui: { click: "c3" }, battle: { laser: "c2" } });
    setSoundSetKeep("ui", "click", "current");
    expect(resolvedSoundSet("ui", "click")).toBe("c1");
    expect(getSoundSetKeeps()).toEqual({ ui: {}, battle: { laser: "c2" } });
  });

  it("a production build ignores the stored set (DEV flag off)", () => {
    setSoundSet("c1");
    setSoundSetKeep("ui", "click", "c2");
    const env = import.meta.env as unknown as Record<string, unknown>;
    const original = env.DEV;
    env.DEV = false;
    try {
      expect(getSoundSet()).toBe("current");
      expect(resolvedSoundSet("ui", "click")).toBe("current");
      expect(getSoundSetKeeps()).toEqual({ ui: {}, battle: {} });
      // Writes are no-ops too: the stored values stay untouched.
      setSoundSet("c3");
      setSoundSetKeep("ui", "click", "c1");
      expect(localStorage.getItem(SOUND_SET_STORAGE_KEY)).toBe("c1");
    } finally {
      env.DEV = original;
    }
    expect(getSoundSet()).toBe("c1");
  });
});
