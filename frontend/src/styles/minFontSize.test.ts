import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

const MIN_PX = 11;

function cssFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) return cssFiles(full);
    return full.endsWith(".css") ? [full] : [];
  });
}

/** Audit rule: nothing is set below 11px (readability floor for a game played at arm's length). */
describe("minimum font size", () => {
  it("has no `font-size` below 11px in any stylesheet", () => {
    const src = resolve(__dirname, "..");
    const offenders: string[] = [];
    for (const file of cssFiles(src)) {
      const lines = readFileSync(file, "utf-8").split(/\r?\n/);
      lines.forEach((line, i) => {
        for (const m of line.matchAll(/font-size:\s*(\d+(?:\.\d+)?)px/g)) {
          const px = Number(m[1]);
          if (px > 0 && px < MIN_PX) offenders.push(`${file.slice(src.length)}:${i + 1} ${m[0]}`);
        }
      });
    }
    expect(offenders).toEqual([]);
  });
});
