/*
 * Strategy windows leave the top bar and the side HUD free (T-0435, WINDOWS_REVIEW N11/N12).
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { PRIMARY_MODAL_SIZE, SIDE_HUD_CLEAR } from "./index";

const tableCss = readFileSync(
  resolve(__dirname, "../../game-shell/components/StrategyCardTable/StrategyCardTable.module.css"),
  "utf-8",
);

describe("strategy window layout (T-0435)", () => {
  it("the Trade primary is capped by the side HUD on both sides, up to 1080 px", () => {
    const trade = String(PRIMARY_MODAL_SIZE[5]);
    expect(trade).toContain("1080px");
    expect(trade).toContain(`var(--vw-ui) - 2 * ${SIDE_HUD_CLEAR}`);
    // The turn panel (with "Activate system") publishes its width; the clearance reads it.
    expect(SIDE_HUD_CLEAR).toContain("--hud-right-w");
  });

  it("the strategy card fan starts below the top bar and below a reaction banner (T-0496 D)", () => {
    const overlay = /\.overlay\s*\{([^}]*)\}/.exec(tableCss)?.[1] ?? "";
    // The top inset is the larger of the top bar and the banner slot, so neither is covered.
    expect(overlay).toMatch(/inset:\s*max\(\s*var\(--map-viewport-top[^;]*--banner-slot-h/);
  });
});
