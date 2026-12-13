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

  it("takes its layer from zIndexVariables.css", () => {
    expect(toast).toMatch(/z-index:\s*var\(--z-table-roll/);
    expect(read("../../styles/zIndexVariables.css")).toMatch(/--z-table-roll:\s*\d+/);
  });
});
