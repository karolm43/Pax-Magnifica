import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * Stacking layers come only from zIndexVariables.css (AGENTS.md "Window layout").
 * T-0440: a production granted by a card during combat is acted in by its owner while the battle
 * stays mounted underneath, so its window must sit above the battle - yet below modals and the
 * reaction banner, which owns the fixed top slot and must never be covered.
 */
const css = readFileSync(resolve(__dirname, "zIndexVariables.css"), "utf-8");
const productionCss = readFileSync(
  resolve(__dirname, "../domains/production/ProductionOverlay.module.css"),
  "utf-8",
);

/** The value of a declaration (line-anchored), never of a token-shaped comment. */
function tokenIn(source: string, name: string): number {
  // Comments are stripped first, so a number quoted in prose can never answer for a declaration.
  const text = source.replace(/\/\*[\s\S]*?\*\//g, "");
  const match = text.match(new RegExp(`^[ \\t]*--${name}\\s*:\\s*(\\d+)\\s*;`, "m"));
  if (!match) throw new Error(`--${name} is not declared`);
  return Number(match[1]);
}
const token = (name: string) => tokenIn(css, name);

describe("z-index layers", () => {
  it("puts the granted production window above the battle and its dock", () => {
    expect(token("z-grant-window")).toBeGreaterThan(token("z-battle-overlay"));
    expect(token("z-grant-window")).toBeGreaterThan(token("z-bottom-dock"));
  });

  it("routes the granted production window and its reopen pill through the grant token", () => {
    expect(productionCss).toMatch(
      /\.overlay\[data-grant-window\]\s*\{[^}]*z-index:\s*var\(--z-grant-window/,
    );
    expect(productionCss).toMatch(
      /\.returnPill\[data-grant-window\]\s*\{[^}]*z-index:\s*var\(--z-grant-window/,
    );
  });

  it("keeps the granted production window below modals and the reaction banner", () => {
    expect(token("z-grant-window")).toBeLessThan(token("z-app-modal"));
    expect(token("z-reaction-banner")).toBeGreaterThan(token("z-grant-window"));
  });

  it("reads declarations, never a token-shaped comment", () => {
    expect(tokenIn(":root {\n  --z-grant-window: 3180;\n}", "z-grant-window")).toBe(3180);
    expect(() =>
      tokenIn("/*\n--z-grant-window: 9999;\n*/", "z-grant-window"),
    ).toThrow();
  });
});
