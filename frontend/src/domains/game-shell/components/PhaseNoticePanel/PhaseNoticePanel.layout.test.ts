import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const read = (name: string) => readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");

describe("the notice toast fits its content (T-0783)", () => {
  const css = read("./PhaseNoticePanel.module.css");
  const panel = /\n\.panel\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";

  it("hugs its content instead of filling the column", () => {
    expect(panel).toContain("width: fit-content");
    expect(panel).not.toMatch(/(^|[^-])width:\s*100%/);
  });

  it("long texts still wrap at the column's max width", () => {
    expect(panel).toContain("max-width: 100%");
    const text = /\n\.text\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
    expect(text).toContain("min-width: 0");
  });
});
