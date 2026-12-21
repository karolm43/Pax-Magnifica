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
    // Keep the left stack stable while the strategy table is up.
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

  it("keeps the turn panel entrance inside the gap above the folded hand", () => {
    expect(read("./TurnControls.module.css")).toMatch(
      /@keyframes zoneRise\s*\{\s*from\s*\{[^}]*translateY\(min\(8px, var\(--slot-gap\)\)\)/,
    );
  });

  it("centres one content-sized track for the grip and cards, keeping the compact side grip", () => {
    const css = read("./TurnControls.module.css");
    const zone = /^\.cardZone \{([^}]*)\}/m.exec(css)?.[1];
    expect(zone).toContain("display: grid;");
    expect(zone).toContain("justify-content: center;");
    expect(css).toMatch(/^\.dragGrip \{[^}]*width: auto;/m);
    expect(css).toMatch(/data-lh-max-940\]\)\) \.cardZone \{[^}]*display: flex;/);
    expect(css).toMatch(/data-lh-max-940\]\)\) \.dragGrip \{[^}]*width: 18px;/);
  });

  it("allows three strategy cards to shrink inside the column and beside the compact grip", () => {
    const css = read("./TurnControls.module.css");
    expect(css).toMatch(/\.cards \{[^}]*max-width: 100%;[^}]*min-width: 0;/);
    expect(css).toMatch(/\.slot \{[^}]*min-width: 0;/);
    expect(css).toMatch(/data-lh-max-940\]\)\) \.cards \{[^}]*flex: 1;/);
  });

  it("the hand dock is always centred on the viewport and ignores --activity-w (T-0847)", () => {
    const raw = read("../BottomHandDock/BottomHandDock.module.css");
    const dock = raw.replace(/\/\*[\s\S]*?\*\//g, "");
    const rule = /\.dock\s*\{([^}]*)\}/.exec(dock)?.[1] ?? "";
    // Symmetric side-clear keeps the left column and the action-column window clear.
    expect(rule).toMatch(/--dock-side:\s*max\([\s\S]*--hud-left-w/);
    expect(rule).not.toContain("--hud-right-w");
    // Width = min(880px, max(300px floor capped by viewport - 24px, viewport - 2 * side-clear));
    // centred by half of the remaining gap. The floor keeps the hand from collapsing to 0px when
    // a side slot reaches half the viewport (at those widths the dock may sit under a side slot).
    expect(rule).toMatch(
      /--dock-w:\s*min\(880px,\s*max\(min\(300px,\s*calc\(100% - 24px\)\),\s*calc\(100% - 2 \* var\(--dock-side\)\)\)\)/,
    );
    expect(rule).toMatch(/min\(300px,\s*calc\(100% - 24px\)\)/);
    expect(rule).toMatch(/left:\s*calc\(50% - var\(--dock-w\) \/ 2\)/);
    // Opening the Activity rail must not move or shrink the dock.
    expect(rule).not.toContain("--activity-w");
    expect(dock).not.toContain("--activity-w");
  });

  it("the dock width gives way to the side-clear instead of spilling (T-0520, T-0847)", () => {
    const dock = read("../BottomHandDock/BottomHandDock.module.css");
    // The header sheds its emblem/separator when squeezed to that width, instead of spilling.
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
