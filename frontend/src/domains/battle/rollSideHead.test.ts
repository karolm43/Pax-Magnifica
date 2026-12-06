import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(resolve(__dirname, "BattleOverlay.module.css"), "utf8");
const center = readFileSync(resolve(__dirname, "BattleCenter.tsx"), "utf8");

function rule(selector: string): string {
  const start = css.indexOf(`${selector} {`);
  expect(start, `${selector} rule exists`).toBeGreaterThanOrEqual(0);
  return css.slice(start, css.indexOf("}", start));
}

describe("roll step header (T-0153)", () => {
  it("keeps the faction name on one line, so both roll buttons stay level", () => {
    const name = rule(".rollSideHead b");
    expect(name).toMatch(/white-space:\s*nowrap/);
    expect(name).toMatch(/overflow:\s*hidden/);
    expect(name).toMatch(/text-overflow:\s*ellipsis/);
  });

  it("shows the full faction name on hover", () => {
    expect(center).toContain("<b title={name}>{name}</b>");
  });
});
