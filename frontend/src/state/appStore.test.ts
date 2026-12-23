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

// T-0867: Fit is a zoom of its own beside the ladder; + and - go on from what is on screen.
describe("board zoom", () => {
  async function board(saved: Record<string, string> = {}) {
    vi.resetModules();
    localStorage.clear();
    for (const [key, value] of Object.entries(saved)) localStorage.setItem(key, value);
    return (await import("@/state/appStore")).useAppStore;
  }

  it.each([
    ["a small window", 0.34, 0.4, 0.3],
    ["a large window", 0.66, 0.75, 0.6],
    ["a fit that is a ladder step", 0.5, 0.6, 0.4],
    ["a fit a hair above a step", 0.502, 0.6, 0.4],
  ])("from Fit in %s (%f) goes to the steps next to it", async (_, fit, above, below) => {
    const store = await board();
    store.getState().setFitZoom(fit);
    expect(store.getState()).toMatchObject({ zoomFitToScreen: true, zoomLevel: fit });
    store.getState().handleZoomIn();
    expect(store.getState()).toMatchObject({ zoomFitToScreen: false, zoomLevel: above });
    store.getState().handleZoomFit();
    expect(store.getState().zoomLevel).toBe(fit);
    store.getState().handleZoomOut();
    expect(store.getState().zoomLevel).toBe(below);
  });

  it("follows the window only while it is at Fit", async () => {
    const store = await board();
    store.getState().setFitZoom(0.66);
    store.getState().setFitZoom(0.4);
    expect(store.getState().zoomLevel).toBe(0.4);
    store.getState().handleZoomFull();
    store.getState().setFitZoom(0.7);
    expect(store.getState().zoomLevel).toBe(1);
  });

  it("a saved 40% is 40%, not Fit, and the steps go on from it", async () => {
    const store = await board({ zoomIndex: "2", zoomFitToScreen: "false" });
    store.getState().setFitZoom(0.66);
    expect(store.getState()).toMatchObject({ zoomFitToScreen: false, zoomLevel: 0.4 });
    store.getState().handleZoomIn();
    expect(store.getState().zoomLevel).toBe(0.5);
  });

  it("opens again at Fit, or at the player's own step; stays put at the end of the ladder", async () => {
    const store = await board();
    store.getState().handleZoomFull();
    const own = await board({ zoomIndex: localStorage.getItem("zoomIndex")!, zoomFitToScreen: "false" });
    expect(own.getState()).toMatchObject({ zoomLevel: 1, zoomFitToScreen: false });
    for (let i = 0; i < 9; i++) own.getState().handleZoomIn();
    expect(own.getState().zoomLevel).toBe(2);
    own.getState().handleZoomFit();
    const again = await board({ zoomIndex: "8", zoomFitToScreen: localStorage.getItem("zoomFitToScreen")! });
    expect(again.getState().zoomFitToScreen).toBe(true);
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
