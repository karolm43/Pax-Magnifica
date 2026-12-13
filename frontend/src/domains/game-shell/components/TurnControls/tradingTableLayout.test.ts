import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

// T-0458: the trading table lays out by the width of its window (Trade primary 632 px,
// Transaction 1080 px), not the viewport. jsdom does not evaluate container queries, so the
// contract is checked on the stylesheet itself.
const css = readFileSync(resolve(__dirname, "TransactionModal.module.css"), "utf-8");

/** Body of the first rule block that starts with `prelude`. */
function block(prelude: string): string {
  const at = css.indexOf(prelude);
  expect(at, `missing ${prelude}`).toBeGreaterThanOrEqual(0);
  let depth = 0;
  for (let i = css.indexOf("{", at); i < css.length; i += 1) {
    if (css[i] === "{") depth += 1;
    if (css[i] === "}") depth -= 1;
    if (depth === 0) return css.slice(at, i + 1);
  }
  throw new Error(`unclosed ${prelude}`);
}

const maxWidth = (rule: string) => Number(/max-width:\s*(\d+)px/.exec(rule)?.[1]);

describe("trading table layout (T-0458)", () => {
  it("makes the table wrapper a named inline-size container", () => {
    expect(block(".table {")).toMatch(/container:\s*trading-table\s*\/\s*inline-size/);
  });

  it("no longer switches the board by viewport width", () => {
    expect(css).not.toMatch(/@media[^{]*\{\s*\.board\b/);
  });

  it("keeps three columns at 1080 px, two at 632 px, one below 500 px", () => {
    expect(block(".board {")).toMatch(/grid-template-columns:(\s*minmax\([^)]*\)){3};/);

    const two = block("@container trading-table (max-width: 819px)");
    expect(two).toMatch(/grid-template-columns:(\s*minmax\([^)]*\)){2};/);
    expect(two).toMatch(/grid-column:\s*1\s*\/\s*-1/);
    // The Transaction window's content (~1040 px) stays above the breakpoint, the Trade primary
    // window's content (~590 px) falls under it.
    expect(maxWidth(two)).toBeLessThan(1000);
    expect(maxWidth(two)).toBeGreaterThan(632);

    const one = block("@container trading-table (max-width: 499px)");
    expect(one).toMatch(/grid-template-columns:\s*minmax\(0, 1fr\);/);
    expect(maxWidth(one)).toBeLessThan(560);
  });
});
