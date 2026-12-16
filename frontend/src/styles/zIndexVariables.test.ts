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
const appModalCss = readFileSync(resolve(__dirname, "../shared/ui/AppModal.module.css"), "utf-8");
const relicCss = readFileSync(
  resolve(__dirname, "../domains/relics/RelicReveal.module.css"),
  "utf-8",
);
const factionBriefingTsx = readFileSync(
  resolve(__dirname, "../domains/briefing/FactionBriefing.tsx"),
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
  it("keeps open header disclosures above guides but below modals and reactions", () => {
    expect(token("z-header-disclosure")).toBeGreaterThan(token("z-tutorial"));
    expect(token("z-header-disclosure")).toBeLessThan(token("z-app-modal"));
    expect(token("z-header-disclosure")).toBeLessThan(token("z-reaction-banner"));
  });

  it("puts the granted production window above the battle and its dock", () => {
    expect(token("z-grant-window")).toBeGreaterThan(token("z-battle-overlay"));
    expect(token("z-grant-window")).toBeGreaterThan(token("z-bottom-dock"));
  });

  it("routes the granted production window through the grant token", () => {
    expect(productionCss).toMatch(
      /\.overlay\[data-grant-window\]\s*\{[^}]*z-index:\s*var\(--z-grant-window/,
    );
  });

  // T-0457: window pills (minimized AppModal / PromptDock, "Open production" - the only way back
  // into a hidden granted production) live in the shared pill tray on --z-minimized-pill.
  it("routes the pill tray and dragged-out pills through the minimized-pill token", () => {
    expect(appModalCss).toMatch(/\.tray\s*\{[^}]*z-index:\s*var\(--z-minimized-pill/);
    expect(appModalCss).toMatch(/\.pill\s*\{[^}]*z-index:\s*var\(--z-minimized-pill/);
  });

  it("puts the pill tray above the battle and a granted production, below modals and the banner", () => {
    expect(token("z-minimized-pill")).toBeGreaterThan(token("z-battle-overlay"));
    expect(token("z-minimized-pill")).toBeGreaterThan(token("z-grant-window"));
    expect(token("z-minimized-pill")).toBeLessThan(token("z-app-modal"));
    expect(token("z-minimized-pill")).toBeLessThan(token("z-reaction-banner"));
  });

  it("keeps the granted production window below modals and the reaction banner", () => {
    expect(token("z-grant-window")).toBeLessThan(token("z-app-modal"));
    expect(token("z-reaction-banner")).toBeGreaterThan(token("z-grant-window"));
  });

  // T-0529: the relic reveal moved onto the shared scene shell; its layer is a token now, and
  // the token keeps the scene's former hard-coded stacking (3300).
  it("puts the relic reveal on its token at its former layer, below modals and the banner", () => {
    expect(token("z-relic-reveal")).toBe(3300);
    expect(token("z-relic-reveal")).toBeGreaterThan(token("z-battle-overlay"));
    expect(token("z-relic-reveal")).toBeLessThan(token("z-app-modal"));
    expect(token("z-relic-reveal")).toBeLessThan(token("z-reaction-banner"));
    expect(relicCss).not.toMatch(/z-index:\s*\d/);
  });

  // T-0617: the faction briefing sits above the setup overlay and below the intro overlay.
  it("puts the faction briefing above setup and below the intro on its own token", () => {
    expect(token("z-faction-briefing")).toBeGreaterThan(token("z-setup-overlay"));
    expect(token("z-faction-briefing")).toBeLessThan(token("z-intro-overlay"));
    expect(factionBriefingTsx).toMatch(/zIndex="var\(--z-faction-briefing\)"/);
  });

  it("reads declarations, never a token-shaped comment", () => {
    expect(tokenIn(":root {\n  --z-grant-window: 3180;\n}", "z-grant-window")).toBe(3180);
    expect(() =>
      tokenIn("/*\n--z-grant-window: 9999;\n*/", "z-grant-window"),
    ).toThrow();
  });
});
