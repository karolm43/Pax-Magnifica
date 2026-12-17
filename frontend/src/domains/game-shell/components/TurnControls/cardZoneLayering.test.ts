import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { fileURLToPath } from "node:url";

const read = (name: string) =>
  readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");

const Z_INDEX_VARS = read("../../../../styles/zIndexVariables.css");

/** Resolve a numeric CSS custom property from the z-index token sheet. */
function cssZVar(name: string): number {
  const match = new RegExp(`${name}\\s*:\\s*(-?\\d+(?:\\.\\d+)?)\\s*;`).exec(Z_INDEX_VARS);
  return Number(match?.[1] ?? Number.NaN);
}

/** The resolved number in the first `z-index` of a CSS rule (literal, var or calc var ± N). */
function zIndex(css: string, selector: string): number {
  const rule = new RegExp(`${selector}\\s*\\{[^}]*z-index:\\s*([^;]+);`).exec(css);
  const value = rule?.[1]?.trim();
  if (!value) return Number.NaN;
  if (/^-?\d+(?:\.\d+)?$/.test(value)) return Number(value);
  const token = /^var\((--[\w-]+)\)$/.exec(value);
  if (token?.[1]) return cssZVar(token[1]);
  const calc = /^calc\(\s*var\((--[\w-]+)\)\s*([+-])\s*(\d+(?:\.\d+)?)\s*\)$/.exec(value);
  if (!calc?.[1] || !calc[2] || !calc[3]) return Number.NaN;
  const base = cssZVar(calc[1]);
  const offset = Number(calc[3]);
  return calc[2] === "-" ? base - offset : base + offset;
}

describe("the strategy-card table never slices the own slot (PT-04)", () => {
  // T-0520: keyed on the table root's STATE FLAGS (StrategyCardTable.tsx: data-decision-zone +
  // data-tutorial-id="strategy-cards", data-collapsed while minimised), never on its aria-label.
  const SELECTOR = '[data-decision-zone][data-tutorial-id="strategy-cards"]:not([data-collapsed])';

  it("hides the Strategy Card slot while the table is up, keyed on its state flags", () => {
    const table = read("../StrategyCardTable/StrategyCardTable.tsx");
    expect(table).toMatch(/data-decision-zone=/);
    expect(table).toMatch(/data-collapsed=/);
    expect(table).toMatch(/data-tutorial-id|tutorialTarget\(TUTORIAL_TARGETS\.strategyCards\)/);
    // The tour id the selector names is the registry's own value for the strategy cards.
    expect(read("../../../tutorial/targets.ts")).toContain('strategyCards: "strategy-cards"');

    const css = read("./TurnControls.module.css");
    expect(css, "the CSS hides on the same state-flag selector").toContain(SELECTOR);
    const rule = /body:has\([^)]*\)\)[\s\S]*?\.cardZone[^{]*\{([^}]*)\}/.exec(css);
    expect(rule, "body:has(<table state flags>) .cardZone rule").not.toBeNull();
    // `visibility`, not `display`: the box keeps its size, so --hud-right-w (window width minus the
    // slot's left edge) stays true and the hand does not jump while the slot is hidden.
    expect(rule?.[1]).toMatch(/visibility:\s*hidden/);
    expect(rule?.[1]).not.toMatch(/display:\s*none/);
    // Never the accessible name again (a rename must not silently un-hide the slot).
    expect(css).not.toContain('aria-label="Strategy Cards on the table"');
    // The React flag carries the same selector and hides via the element's own attribute.
    expect(css).toMatch(/\.cardZone\[data-strategy-table\]/);
    const source = read("./TurnControls.tsx");
    expect(source).toContain("STRATEGY_TABLE_UP_SELECTOR");
    expect(source).toContain(SELECTOR);
    expect(source).toMatch(/useDomPresence\(STRATEGY_TABLE_UP_SELECTOR\)/);
  });

  it("makes the hidden slot inert and takes it out of the tour (T-0520)", () => {
    const source = read("./TurnControls.tsx");
    // Inert while the table is up: the Play button is no tab stop on an invisible slot.
    expect(source).toMatch(/inert=\{strategyTableUp \|\| undefined\}/);
    expect(source).toMatch(/data-strategy-table=\{strategyTableUp \|\| undefined\}/);
    // The tour target is only spread while the slot is shown, so a tour step skips it entirely.
    expect(source).toMatch(
      /\{\.\.\.\(strategyTableUp \? \{\} : tutorialTarget\(TUTORIAL_TARGETS\.ownStrategyCard\)\)\}/,
    );
    expect(source).not.toMatch(/\{\.\.\.tutorialTarget\(TUTORIAL_TARGETS\.ownStrategyCard\)\}/);
  });

  it("the hand ends before the slot instead of centring under it", () => {
    const dock = read("../BottomHandDock/BottomHandDock.module.css");
    const rule = /\.dock\s*\{([^}]*)\}/.exec(dock)?.[1] ?? "";
    expect(rule).toMatch(/--dock-right-clear:[^;]*--hud-right-w/);
    expect(rule).toMatch(/left:\s*max\([\s\S]*--dock-left-min[\s\S]*--dock-avail/);
    expect(rule).toContain("calc(100% - var(--dock-left-min) - var(--dock-right-clear))");
    expect(rule).not.toMatch(/margin-inline:\s*auto/);
  });

  it("the dock width gives way to the room between BOTH slots at 1280 (T-0520)", () => {
    // 1280 + tactical dock (--hud-left-w) + two strategy cards (--hud-right-w): the 560px floor
    // alone ran ~124px under the slot, because the left clamp won over the right clear. The width
    // is now also capped by the room between the slots (--dock-avail), so both edges hold at once.
    const dock = read("../BottomHandDock/BottomHandDock.module.css");
    const rule = /\.dock\s*\{([^}]*)\}/.exec(dock)?.[1] ?? "";
    expect(rule).toMatch(/--dock-avail:\s*calc\(100% - var\(--dock-left-min\) - var\(--dock-right-clear\)\)/);
    // No floor above 0 (attempt 2): a 260px floor broke the clamp whenever avail < 260px.
    expect(rule).toMatch(/--dock-w:[\s\S]*max\(0px,\s*var\(--dock-avail\)\)/);
    expect(rule).not.toMatch(/max\(260px,\s*var\(--dock-avail\)\)/);
    // And the header sheds its emblem/separator when squeezed to that width, instead of spilling.
    expect(dock).toMatch(/@container hand-dock \(max-width: 420px\)[\s\S]*?\.who\s*\{[^}]*display:\s*none/);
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
