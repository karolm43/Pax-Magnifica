import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  cleanupLegacyWindowPositionsOnce,
  clearSlotPosition,
  DECISION_MAY_COVER,
  EXCLUSIVE_SLOT_PAIRS,
  LEGACY_CLEANUP_FLAG_KEY,
  LEGACY_PANEL_KEYS,
  readSlotPosition,
  resetAllWindowPositions,
  slotStorageKey,
  subscribeWindowSlot,
  subscribeWindowPositionsReset,
  WINDOW_SLOTS,
  writeSlotPosition,
} from "./windowSlots";

beforeEach(() => {
  localStorage.clear();
});

describe("window slot store (T-0738)", () => {
  it("round-trips a position per slot under windowSlot.v1:<slotId>", () => {
    WINDOW_SLOTS.forEach((slot, index) => {
      expect(slotStorageKey(slot)).toBe(`windowSlot.v1:${slot}`);
      const position = { x: 10 + index, y: 100 + index };
      writeSlotPosition(slot, position);
      expect(readSlotPosition(slot)).toEqual(position);
      clearSlotPosition(slot);
      expect(readSlotPosition(slot)).toBeNull();
    });
  });

  it("a corrupt, missing or non-finite entry reads as the default (null)", () => {
    const key = slotStorageKey("action");
    localStorage.setItem(key, "{not json");
    expect(readSlotPosition("action")).toBeNull();

    localStorage.setItem(key, JSON.stringify({ x: "10", y: 20 }));
    expect(readSlotPosition("action")).toBeNull();

    localStorage.setItem(key, JSON.stringify({ x: 10 }));
    expect(readSlotPosition("action")).toBeNull();

    localStorage.setItem(key, "null");
    expect(readSlotPosition("action")).toBeNull();

    // write ignores a non-finite position and keeps whatever was stored
    writeSlotPosition("action", { x: 12, y: 34 });
    writeSlotPosition("action", { x: Number.NaN, y: 50 });
    expect(readSlotPosition("action")).toEqual({ x: 12, y: 34 });
  });

  it("a legacy key never feeds a slot (old keys are dropped, not migrated)", () => {
    localStorage.setItem("ds.floating.Politics", JSON.stringify({ x: 90, y: 90 }));
    localStorage.setItem("panel:chat", JSON.stringify({ x: 90, y: 90 }));
    expect(readSlotPosition("decision")).toBeNull();
    expect(readSlotPosition("chat")).toBeNull();
  });

  it("resetAllWindowPositions clears slot, pill and legacy keys and notifies subscribers", () => {
    writeSlotPosition("action", { x: 30, y: 40 });
    localStorage.setItem("minimizedPill.pos.v2:Construction", JSON.stringify({ x: 5, y: 6 }));
    localStorage.setItem("ds.floating.Politics", JSON.stringify({ x: 7, y: 8 }));
    for (const legacy of LEGACY_PANEL_KEYS) {
      localStorage.setItem(legacy, JSON.stringify({ x: 1, y: 2 }));
    }
    localStorage.setItem("unrelated.setting", "keep");

    const slotListener = vi.fn();
    const resetListener = vi.fn();
    const unsubscribeSlot = subscribeWindowSlot("action", slotListener);
    const unsubscribeReset = subscribeWindowPositionsReset(resetListener);

    resetAllWindowPositions();

    expect(readSlotPosition("action")).toBeNull();
    expect(localStorage.getItem("minimizedPill.pos.v2:Construction")).toBeNull();
    expect(localStorage.getItem("ds.floating.Politics")).toBeNull();
    for (const legacy of LEGACY_PANEL_KEYS) {
      expect(localStorage.getItem(legacy)).toBeNull();
    }
    expect(localStorage.getItem("unrelated.setting")).toBe("keep");
    expect(slotListener).toHaveBeenCalledTimes(1);
    expect(resetListener).toHaveBeenCalledTimes(1);

    unsubscribeSlot();
    unsubscribeReset();
    resetAllWindowPositions();
    expect(slotListener).toHaveBeenCalledTimes(1);
    expect(resetListener).toHaveBeenCalledTimes(1);
  });

  it("a slot write notifies only subscribers of that slot", () => {
    const action = vi.fn();
    const chat = vi.fn();
    const offAction = subscribeWindowSlot("action", action);
    const offChat = subscribeWindowSlot("chat", chat);
    writeSlotPosition("action", { x: 1, y: 2 });
    expect(action).toHaveBeenCalledTimes(1);
    expect(chat).not.toHaveBeenCalled();
    clearSlotPosition("action");
    expect(action).toHaveBeenCalledTimes(2);
    expect(chat).not.toHaveBeenCalled();
    offAction();
    offChat();
  });

  it("legacy keys are removed by the one-time cleanup and pill keys are kept", () => {
    localStorage.setItem("ds.floating.Politics", JSON.stringify({ x: 1, y: 1 }));
    localStorage.setItem("minimizedPill.pos.v2:Decisions", JSON.stringify({ x: 2, y: 2 }));
    for (const legacy of LEGACY_PANEL_KEYS) {
      localStorage.setItem(legacy, JSON.stringify({ x: 3, y: 3 }));
    }

    cleanupLegacyWindowPositionsOnce();

    expect(localStorage.getItem("ds.floating.Politics")).toBeNull();
    for (const legacy of LEGACY_PANEL_KEYS) {
      expect(localStorage.getItem(legacy)).toBeNull();
    }
    // Pills keep their own per-label keys; only the reset function clears them.
    expect(localStorage.getItem("minimizedPill.pos.v2:Decisions")).not.toBeNull();
    expect(localStorage.getItem(LEGACY_CLEANUP_FLAG_KEY)).toBe("1");

    // One-time: a later call does not touch anything.
    localStorage.setItem("panel:chat", JSON.stringify({ x: 4, y: 4 }));
    cleanupLegacyWindowPositionsOnce();
    expect(localStorage.getItem("panel:chat")).not.toBeNull();
  });

  it("declares the exclusive slot pairs with reasons", () => {
    expect(EXCLUSIVE_SLOT_PAIRS).toEqual([
      ["action", "phase"],
      ["response", "phase"],
      ["move-route", "phase"],
      // T-0740: the four pairs that can never be open in one browser at once.
      ["decision", "decisions-column"],
      ["phase", "decisions-column"],
      ["action", "response"],
      ["move-route", "response"],
    ]);
    for (const [a, b] of EXCLUSIVE_SLOT_PAIRS) {
      expect(WINDOW_SLOTS).toContain(a);
      expect(WINDOW_SLOTS).toContain(b);
      expect(a).not.toBe(b);
    }
    // Every pair carries its one-line reason in the source (the list's own contract).
    const source = readFileSync(resolve(__dirname, "windowSlots.ts"), "utf8");
    const start = source.indexOf("EXCLUSIVE_SLOT_PAIRS:");
    const block = source.slice(start, source.indexOf("];", start));
    const pairLines = block.split("\n").filter((line) => /^\s*\["/.test(line));
    expect(pairLines).toHaveLength(EXCLUSIVE_SLOT_PAIRS.length);
    const lines = block.split("\n");
    for (const pairLine of pairLines) {
      expect(lines[lines.indexOf(pairLine) - 1]).toMatch(/^\s*\/\/ \S/);
    }
  });

  it("lets the decision window cover only waiting windows (T-0740 user decision)", () => {
    expect(DECISION_MAY_COVER).toEqual([
      "action",
      "response",
      "move-route",
      "phase",
      "game-state",
      "chat",
    ]);
    for (const slot of DECISION_MAY_COVER) expect(WINDOW_SLOTS).toContain(slot);
    // Never the chrome-like slots the player reads while deciding.
    for (const kept of ["decision", "decisions-column", "turn-cards", "turn-actions", "chess-clock"]) {
      expect(DECISION_MAY_COVER).not.toContain(kept);
    }
  });
});
