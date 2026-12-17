import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const read = (name: string) => readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");

describe("the table-roll toast clears the hand (PT-06)", () => {
  const toast = /\.toast\s*\{([^}]*)\}/.exec(read("./TableRoll.module.css"))?.[1] ?? "";

  it("stands above the hand dock's published height, not at a fixed offset", () => {
    expect(toast).toMatch(/bottom:\s*calc\(var\(--hand-dock-clear, \d+px\) \+ 12px\)/);
    expect(toast).not.toMatch(/bottom:\s*\d+px\s*;/);
    // The dock is the one that publishes the variable.
    expect(read("../game-shell/components/BottomHandDock/useHandDockClear.ts")).toContain(
      'HAND_DOCK_CLEAR = "--hand-dock-clear"',
    );
  });

  it("uses the canonical 54px folded-bar fallback, like every other consumer (T-0520)", () => {
    expect(toast).toMatch(/bottom:\s*calc\(var\(--hand-dock-clear, 54px\) \+ 12px\)/);
    expect(toast).not.toMatch(/--hand-dock-clear,\s*84px/);
    expect(read("../game-shell/components/BottomHandDock/useHandDockClear.ts")).toContain(
      "HAND_DOCK_CLEAR_FALLBACK_PX = 54",
    );
  });

  it("shifts left of the strategy-card slot instead of reaching into it (T-0520)", () => {
    // T-0673: the action panel publishes the shared left edge of the stacked card and action slots.
    const controls = read("../game-shell/components/TurnControls/TurnControls.module.css");
    for (const selector of ["cardZone", "actionZone"]) {
      const slot = new RegExp(`^\\.${selector}\\s*\\{([^}]*)\\}`, "m").exec(controls)?.[1] ?? "";
      expect(slot).toMatch(/^\s*right:\s*calc\(var\(--activity-w, 0px\) \+ 16px\);/m);
      expect(slot).toMatch(/^\s*width:\s*268px;/m);
    }
    expect(read("../game-shell/components/TurnControls/TurnControls.tsx")).toMatch(
      /useHudMetric\(\s*actionDrag\.el,\s*"--hud-right-w",\s*\(rect\) => window\.innerWidth - rect\.left,\s*!actionDrag\.isMoved && !folded/,
    );
    expect(toast).toMatch(/max-width:\s*min\(92vw, 520px\)/);
    expect(toast).toMatch(/transform:\s*translateX\(\s*calc\(\s*-50% - min\(\s*max\(0px,\s*calc\(var\(--hud-right-w, 0px\) \+ 272px - 50vw\)\)/);
    // The shift is clamped so the toast's left edge keeps an 8px margin on narrow windows.
    expect(toast).toMatch(/max\(0px,\s*calc\(50vw - 268px\)\)/);
  });

  it("takes its layer from zIndexVariables.css", () => {
    expect(toast).toMatch(/z-index:\s*var\(--z-table-roll/);
    expect(read("../../styles/zIndexVariables.css")).toMatch(/--z-table-roll:\s*\d+/);
  });
});
