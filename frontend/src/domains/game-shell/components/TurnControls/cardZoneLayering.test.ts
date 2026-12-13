import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { fileURLToPath } from "node:url";

const read = (name: string) =>
  readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");

/** The number in the first `z-index` of a CSS rule. */
function zIndex(css: string, selector: string): number {
  const rule = new RegExp(`${selector}\\s*\\{[^}]*z-index:\\s*(\\d+)`).exec(css);
  return Number(rule?.[1] ?? Number.NaN);
}

describe("the strategy-card table never slices the own slot (PT-04)", () => {
  // The marker is the table's own accessible name (StrategyCardTable.tsx, owned by T-0496).
  const MARKER = 'aria-label="Strategy Cards on the table"';

  it("hides the Strategy Card slot while the table marker is on the page", () => {
    expect(read("../StrategyCardTable/StrategyCardTable.tsx")).toContain(MARKER);
    const css = read("./TurnControls.module.css");
    const rule = new RegExp(
      String.raw`:global\(body:has\(\[${MARKER.replace(/[[\]()]/g, "\\$&")}\]\)\)\s*\.cardZone\s*\{([^}]*)\}`,
    ).exec(css);
    expect(rule, "body:has(<table marker>) .cardZone rule").not.toBeNull();
    // `visibility`, not `display`: the box keeps its size, so --hud-right-w (window width minus the
    // slot's left edge) stays true and the hand does not jump while the slot is hidden.
    expect(rule?.[1]).toMatch(/visibility:\s*hidden/);
    expect(rule?.[1]).not.toMatch(/display:\s*none/);
  });

  it("the hand ends before the slot instead of centring under it", () => {
    const dock = read("../BottomHandDock/BottomHandDock.module.css");
    const rule = /\.dock\s*\{([^}]*)\}/.exec(dock)?.[1] ?? "";
    expect(rule).toMatch(/--dock-right-clear:[^;]*--hud-right-w/);
    expect(rule).toMatch(/left:\s*max\([\s\S]*--dock-left-min[\s\S]*--dock-right-clear/);
    expect(rule).not.toMatch(/margin-inline:\s*auto/);
  });
});

describe("the status window keeps its buttons clear", () => {
  it("puts the Strategy Card zone behind the status panel while the status phase runs", () => {
    // At 1366 the card used to lie on "Done scoring" / "Score nothing" - the click everybody waits for.
    const source = read("./TurnControls.tsx");
    expect(source).toContain("data-status-phase");
    expect(zIndex(read("./TurnControls.module.css"), "\\.cardZone\\[data-status-phase\\]")).toBeLessThan(
      zIndex(read("../StatusPhasePanel/StatusPhasePanel.module.css"), "\\.panel"),
    );
  });
});
