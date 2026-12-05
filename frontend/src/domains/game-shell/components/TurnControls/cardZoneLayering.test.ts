import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { fileURLToPath } from "node:url";

const read = (name: string) =>
  readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");

/** The number in the first `z-index` of a CSS rule. */
function zIndex(css: string, selector: string): number {
  const rule = new RegExp(`${selector}\\s*\\{[^}]*z-index:\\s*(\\d+)`).exec(css);
  return Number(rule?.[1] ?? Number.NaN);
}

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
