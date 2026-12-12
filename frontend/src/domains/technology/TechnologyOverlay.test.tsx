import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { getTechData } from "@/entities/lookup/tech";
import { TechnologyOverlay } from "./TechnologyOverlay";
import { toResearchOptions, type TechRow } from "./techModel";

/**
 * T-0438 (docs/audit/2026-12-09/WINDOWS_REVIEW.md item 11): a technology tile shows its whole
 * name on up to two lines (the tile grows in height, not width) instead of one line cut with
 * "..."; the full name is the tile's accessible name.
 */

const css = readFileSync(resolve(__dirname, "TechnologyOverlay.module.css"), "utf8");
const block = (selector: string) =>
  new RegExp(`\\n${selector.replace(/[.[\]]/g, "\\$&")}\\s*\\{([^}]*)\\}`).exec(css)?.[1] ?? "";

describe("TechnologyOverlay tile names (T-0438)", () => {
  it("names the tile by the full catalog name and wraps it to two lines", () => {
    const name = getTechData("pi")!.name;
    const row: TechRow = {
      id: "pi",
      name,
      color: "CYBERNETIC",
      unitUpgrade: false,
      faction: null,
      baseUpgrade: null,
      prerequisites: ["CYBERNETIC"],
      missing: {},
      status: "available",
    };
    render(
      <TechnologyOverlay
        options={toResearchOptions({ tree: [row] })}
        title="Research"
        subtitle="Choose a technology"
        playerRgb="0 0 0"
        playerName="Player"
        busy={false}
        onResearch={() => {}}
      />,
    );
    expect(screen.getByRole("button", { name: `${name} - Can research` })).toBeTruthy();

    const tileName = block(".tileName");
    expect(tileName).toMatch(/-webkit-line-clamp:\s*2/);
    expect(tileName).not.toMatch(/text-overflow|white-space:\s*nowrap/);
    // Width comes from the grid column; only the height may grow.
    expect(block(".tile")).toMatch(/min-height:\s*52px/);
    expect(block(".tile")).not.toMatch(/(^|[^-])height:\s*\d/);
  });
});
