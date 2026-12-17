import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const read = (rel: string) => readFileSync(resolve(__dirname, rel), "utf-8");
const typography = read("../styles/typography.css");
const dsModule = read("ds.module.css");
const base = read("base.css");
const tokens = read("tokens.css");

/** T-0295: 12 px is the floor for UI text; the small type roles sit on it. */
const FLOOR_PX = 12;

function toPx(value: string): number | null {
  const m = /^(\d*\.?\d+)(px|rem)$/.exec(value.trim());
  if (!m) return null;
  const n = Number(m[1]);
  return m[2] === "rem" ? n * 16 : n;
}

describe("font floor (T-0295)", () => {
  it.each(["--text-micro", "--text-label", "--text-meta"])("%s is at least 12px", (role) => {
    const m = new RegExp(`${role}:\\s*([^;]+);`).exec(typography);
    expect(m).not.toBeNull();
    expect(toPx(m![1])).toBeGreaterThanOrEqual(FLOOR_PX);
  });

  it("no design-system font-size literal or fallback is under 12px", () => {
    const offenders: string[] = [];
    for (const [name, css] of Object.entries({ dsModule, base, tokens })) {
      for (const decl of css.matchAll(/font-size:\s*([^;}]+)/g)) {
        for (const lit of decl[1].matchAll(/(\d*\.?\d+)(px|rem)\b/g)) {
          const px = toPx(lit[0]);
          if (px !== null && px < FLOOR_PX) offenders.push(`${name}: ${decl[0]}`);
        }
      }
    }
    const fz = /--ds-fz-xs:\s*([^;]+);/.exec(tokens);
    const alias = /^var\((--[\w-]+)\)$/.exec(fz![1].trim());
    const resolved = alias
      ? new RegExp(`${alias[1]}:\\s*([^;]+);`).exec(typography)![1]
      : fz![1];
    expect(toPx(resolved)).toBeGreaterThanOrEqual(FLOOR_PX);
    expect(offenders).toEqual([]);
  });
});
