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
  // T-0438 replaced the one-line ellipsis: the name wraps to two lines and always reserves both,
  // so a short and a long faction name still put both roll buttons at the same height.
  it("reserves two lines for the faction name, so both roll buttons stay level", () => {
    const name = rule(".rollSideHead b");
    expect(name).toMatch(/min-height:\s*2\.4em/);
    expect(name).toMatch(/line-height:\s*1\.2/);
    expect(name).toMatch(/-webkit-line-clamp:\s*2/);
    expect(name).toMatch(/overflow:\s*hidden/);
    expect(name).not.toMatch(/text-overflow|white-space:\s*nowrap/);
  });

  it("shows the full faction name on hover", () => {
    expect(center).toContain("<b title={name}>{name}</b>");
  });
});
