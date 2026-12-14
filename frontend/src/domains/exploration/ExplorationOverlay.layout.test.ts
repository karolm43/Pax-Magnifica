import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * T-0529: exploration rides the shared scene shell. The shell owns the fixed overlay, banner
 * clearance, centring and the one scroll, so the overlay component only passes the shell props
 * and its CSS must not re-introduce a second scroller or a left-weighted stage.
 */
const tsx = readFileSync(resolve(__dirname, "ExplorationOverlay.tsx"), "utf-8");
const css = readFileSync(resolve(__dirname, "ExplorationOverlay.module.css"), "utf-8");

function rule(selector: string): string {
  const match = new RegExp(`\\${selector}\\s*\\{([^}]*)\\}`).exec(css);
  if (!match) throw new Error(`${selector} rule not found`);
  return match[1];
}

describe("ExplorationOverlay on the scene shell (T-0529)", () => {
  it("opens through FullscreenWindow layout=scene on the exploration layer, keeping its markers", () => {
    expect(tsx).toMatch(/layout="scene"/);
    expect(tsx).toMatch(/sceneZ="var\(--z-exploration-overlay\)"/);
    expect(tsx).toMatch(/data-fullscreen-overlay=""/);
    expect(tsx).toMatch(/data-blocking-scene=""/);
  });

  it("keeps the overlay skin off layout: no fixed overlay or own centring left in .overlay", () => {
    const overlay = rule(".overlay");
    expect(overlay).not.toMatch(/position:\s*fixed/);
    expect(overlay).not.toMatch(/place-items/);
    expect(overlay).not.toMatch(/z-index/);
  });

  it("widens the panel to 960px and leaves scrolling to the shell (one scroll)", () => {
    const panel = rule(".panel");
    expect(panel).toMatch(/width:\s*min\(960px,\s*100%\)/);
    expect(panel).not.toMatch(/overflow/);
    expect(panel).not.toMatch(/max-height/);
  });

  it("balances the stage: card and options centred as a group, options capped", () => {
    const stage = rule(".stage");
    expect(stage).toMatch(/grid-template-columns:\s*minmax\(260px,\s*340px\)\s+minmax\(0,\s*420px\)/);
    expect(stage).toMatch(/justify-content:\s*center/);
  });
});
