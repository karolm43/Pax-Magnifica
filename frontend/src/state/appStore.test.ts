import { describe, expect, it, vi } from "vitest";

const STORAGE_KEY = "ti4_settings";

/** Imports a fresh copy of `appStore` (the settings store is created at module import). */
async function importStore() {
  const { useSettingsStore } = await import("@/state/appStore");
  return useSettingsStore;
}

/** Rehydrates the settings store from the given stored object (or an empty browser). */
async function loadStore(stored: Record<string, unknown> | null) {
  vi.resetModules();
  localStorage.clear();
  if (stored) localStorage.setItem(STORAGE_KEY, JSON.stringify(stored));
  return importStore();
}

// T-0703: the UI scale slider is per browser; old settings without the key load as 100%.
describe("uiScale setting", () => {
  it("starts a fresh browser at 1.0", async () => {
    const settings = (await loadStore(null)).getState().settings;
    expect(settings.uiScale).toBe(1);
  });

  it("loads as 1.0 when the stored settings predate the key", async () => {
    const settings = (await loadStore({ chessClockEnabled: true })).getState().settings;
    expect(settings.uiScale).toBe(1);
  });

  it("keeps a stored in-range value and clamps an out-of-range one", async () => {
    expect((await loadStore({ uiScale: 1.35 })).getState().settings.uiScale).toBe(1.35);
    expect((await loadStore({ uiScale: 9 })).getState().settings.uiScale).toBe(1.5);
    expect((await loadStore({ uiScale: "big" })).getState().settings.uiScale).toBe(1);
  });
});

// T-0442: a map pick carries either one selected id or a list (multi-select windows).
describe("isMapPickSelected", () => {
  it("matches a single id, a list, and nothing when empty", async () => {
    const { isMapPickSelected } = await import("@/state/appStore");
    expect(isMapPickSelected("jord", "jord")).toBe(true);
    expect(isMapPickSelected("jord", "darien")).toBe(false);
    expect(isMapPickSelected(["jord", "darien"], "darien")).toBe(true);
    expect(isMapPickSelected(["jord", "darien"], "mr")).toBe(false);
    expect(isMapPickSelected([], "jord")).toBe(false);
    expect(isMapPickSelected(null, "jord")).toBe(false);
    expect(isMapPickSelected(undefined, "jord")).toBe(false);
  });
});

// T-0314: new games default to 10 s reaction windows (user decision 2026-12-10).
describe("reaction window default", () => {
  it("starts a fresh browser at 10 s", async () => {
    const settings = (await loadStore(null)).getState().settings;
    expect(settings.reactionWindowSeconds).toBe(10);
  });

  it("migrates the old stored defaults (4, 5 and 20 s) to 10 s", async () => {
    for (const oldDefault of [4, 5, 20]) {
      const settings = (await loadStore({ reactionWindowSeconds: oldDefault })).getState().settings;
      expect(settings.reactionWindowSeconds, `stored ${oldDefault}`).toBe(10);
    }
  });

  it("keeps a length the host picked themselves", async () => {
    const settings = (await loadStore({ reactionWindowSeconds: 30 })).getState().settings;
    expect(settings.reactionWindowSeconds).toBe(30);
  });

  it("migrates once, so a 20 s saved afterwards survives a reload", async () => {
    const first = await loadStore({ reactionWindowSeconds: 20 });
    expect(first.getState().settings.reactionWindowSeconds).toBe(10);

    // The host deliberately picks 20 s back after the migration.
    first.getState().updateSettings({ reactionWindowSeconds: 20 });

    // Reload without touching storage: the migration must not run a second time.
    vi.resetModules();
    const reloaded = await importStore();
    expect(reloaded.getState().settings.reactionWindowSeconds).toBe(20);
  });
});
