import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * T-0299: 12 px is the floor for UI text everywhere (user decision 2026-12-09).
 * A kept literal below the floor (zoomable map world, pages/Dev*, text baked
 * into an image) carries a `font-floor-exempt: <reason>` marker on the same
 * line and is skipped. `max(var(--text-...), <x>em)` counts as floored: the
 * var() term keeps it at the floor however small the em term gets.
 */
const MIN_PX = 12;
const MIN_REM = 0.75;
/** A bare `em` below 1 can sit on a 12 px parent and render under the floor (T-0627). */
const MIN_EM = 1;
const EXEMPT_MARKER = "font-floor-exempt";

type LineKind = "css" | "ts";

function underFloor(value: number, unit: string): boolean {
  if (unit === "px") return value > 0 && value < MIN_PX;
  if (unit === "rem") return value > 0 && value < MIN_REM;
  if (unit === "em") return value > 0 && value < MIN_EM;
  return false;
}

/** Blank out each `max(...)` span that floors through a `--text-` var (nested parens safe). */
function maskFlooredMax(line: string): string {
  const chars = line.split("");
  for (const m of line.matchAll(/max\(/g)) {
    const start = m.index;
    let depth = 0;
    let end = -1;
    for (let i = start + 3; i < line.length; i++) {
      if (line[i] === "(") depth++;
      else if (line[i] === ")") {
        depth--;
        if (depth === 0) {
          end = i;
          break;
        }
      }
    }
    if (end === -1) continue;
    if (!/var\(\s*--text-/.test(line.slice(start, end + 1))) continue;
    for (let i = start; i <= end; i++) chars[i] = " ";
  }
  return chars.join("");
}

/**
 * Sub-floor font-size tokens on one line. Returns one offender label per hit;
 * an exempt-marked line and floored `max(var(--text-...), ...)` spans pass.
 * CSS font contexts checked: `font-size:` values (px/rem/em everywhere in the
 * value, which covers var() fallbacks and every clamp() argument in that
 * value), `var(--text-*, <n>unit)` fallbacks anywhere, `--text-*:` definitions
 * (including a clamp() floor), and the size term of the `font:` shorthand
 * (the part before `/`; what follows the slash is line-height, not size).
 * TS/TSX lines additionally check inline `fontSize`.
 */
function offendersInLine(line: string, kind: LineKind): string[] {
  if (line.includes(EXEMPT_MARKER)) return [];
  const masked = maskFlooredMax(line);
  const offenders = new Set<string>();

  const scanSizes = (fragment: string, label: string) => {
    for (const m of fragment.matchAll(/(-?\d*\.?\d+)(px|rem|em)\b/g)) {
      if (underFloor(Number(m[1]), m[2])) offenders.add(`${label} ${m[0]}`);
    }
  };

  // `font-size:` declarations (value runs to the next `;` or `}`).
  for (const decl of masked.matchAll(/font-size\s*:\s*([^;{}]+)/g)) {
    const value = decl[1];
    if (/\b(smaller|x-small|xx-small)\b/.test(value)) {
      offenders.add(`font-size ${value.trim()}`);
    }
    scanSizes(value, "font-size");
  }

  // `var(--text-*, <n>unit)` fallbacks, wherever the var is used.
  for (const m of masked.matchAll(/var\(\s*(--text-[\w-]+)\s*,\s*(-?\d*\.?\d+)(px|rem|em)\b/g)) {
    if (underFloor(Number(m[2]), m[3])) offenders.add(`var(${m[1]}, ${m[2]}${m[3]})`);
  }

  // `--text-*:` definitions (a direct size, or the floor of a clamp()).
  for (const m of masked.matchAll(/--text-[\w-]+\s*:\s*(-?\d*\.?\d+)(px|rem|em)\b/g)) {
    if (underFloor(Number(m[1]), m[2])) offenders.add(`definition ${m[0]}`);
  }
  for (const m of masked.matchAll(/--text-[\w-]+\s*:\s*clamp\(\s*(-?\d*\.?\d+)(px|rem|em)\b/g)) {
    if (underFloor(Number(m[1]), m[2])) offenders.add(`definition clamp floor ${m[0]}`);
  }

  // `font:` shorthand: only the size term before any `/line-height`.
  if (kind === "css") {
    for (const decl of masked.matchAll(/(?:^|[\s{;,(\[])font\s*:\s*([^;{}]+)/g)) {
      scanSizes(decl[1].split("/")[0], "font shorthand");
    }
  } else {
    for (const m of masked.matchAll(/font\s*:\s*(["'`])((?:(?!\1)[^\\]|\\.)*)\1/g)) {
      scanSizes(m[2].split("/")[0], "font shorthand");
    }
    // Inline `fontSize`: a bare number is px in React styles.
    for (const m of masked.matchAll(/fontSize\s*:\s*(-?\d*\.?\d+)(px|rem|em)?\b/g)) {
      if (underFloor(Number(m[1]), m[2] ?? "px")) offenders.add(`fontSize ${m[0]}`);
    }
    for (const m of masked.matchAll(/fontSize\s*:\s*(["'`])\s*(-?\d*\.?\d+)(px|rem|em)\b/g)) {
      if (underFloor(Number(m[2]), m[3])) offenders.add(`fontSize ${m[0]}`);
    }
    for (const m of masked.matchAll(/fontSize\s*:\s*["'`](smaller|x-small|xx-small)["'`]/g)) {
      offenders.add(`fontSize ${m[0]}`);
    }
  }

  return [...offenders];
}

interface SourceFile {
  path: string;
  kind: LineKind;
}

function sourceFiles(dir: string): SourceFile[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) return sourceFiles(full);
    if (full.endsWith(".css")) return [{ path: full, kind: "css" as const }];
    if (/(^|\.)(test|spec)\.[tj]sx?$/.test(name)) return [];
    if (full.endsWith(".ts") || full.endsWith(".tsx")) {
      return [{ path: full, kind: "ts" as const }];
    }
    return [];
  });
}

const srcDir = resolve(__dirname, "..");
const typographyCss = readFileSync(resolve(__dirname, "typography.css"), "utf-8");

describe("minimum font size (12px floor, T-0299)", () => {
  it("has no UI text size under 12px in any stylesheet or inline style", () => {
    const offenders: string[] = [];
    for (const { path, kind } of sourceFiles(srcDir)) {
      const lines = readFileSync(path, "utf-8").split(/\r?\n/);
      lines.forEach((line, i) => {
        for (const hit of offendersInLine(line, kind)) {
          offenders.push(`${path.slice(srcDir.length)}:${i + 1} ${hit}`);
        }
      });
    }
    expect(offenders).toEqual([]);
  });

  it("the checker bites: sub-floor samples are reported, marked and floored ones are not", () => {
    const badCss = [
      "font-size: 11px;",
      "font-size: smaller;",
      "font-size: x-small;",
      "font-size: var(--text-micro, 10px);",
      "font: 700 11px/1.4 sans-serif;",
      "font-size: clamp(10px, 2vw, 14px);",
      "font-size: 0.5rem;",
      "font-size: 0.6em;",
      "font-size: 0.88em;",
    ];
    for (const sample of badCss) {
      expect(offendersInLine(sample, "css"), sample).not.toEqual([]);
      expect(
        offendersInLine(`${sample} /* font-floor-exempt: sample */`, "css"),
        sample,
      ).toEqual([]);
    }
    const badTs = ["fontSize: 11", 'fontSize: "10px"', 'fontSize: "0.5rem"', 'fontSize: "smaller"'];
    for (const sample of badTs) {
      expect(offendersInLine(sample, "ts"), sample).not.toEqual([]);
      expect(
        offendersInLine(`${sample} /* font-floor-exempt: sample */`, "ts"),
        sample,
      ).toEqual([]);
    }
    // Floored shape and on-floor sizes pass.
    expect(offendersInLine("font-size: max(var(--text-data), 0.8333em);", "css")).toEqual([]);
    expect(offendersInLine("font-size: max(var(--text-data), 0.88em);", "css")).toEqual([]);
    expect(offendersInLine("font-size: 1em;", "css")).toEqual([]);
    expect(offendersInLine("font-size: 12px;", "css")).toEqual([]);
    expect(offendersInLine("fontSize: 12", "ts")).toEqual([]);
  });

  it.each(["--text-micro", "--text-label", "--text-meta"])(
    "%s in typography.css is at least 0.75rem",
    (role) => {
      const m = new RegExp(`${role}:\\s*(-?\\d*\\.?\\d+)(rem|px|em)\\b`).exec(typographyCss);
      expect(m, role).not.toBeNull();
      const value = Number(m![1]);
      const rem = m![2] === "px" ? value / 16 : value;
      expect(rem).toBeGreaterThanOrEqual(MIN_REM);
    },
  );

  it("typography.css floors a bare <small> at 12px or more", () => {
    expect(typographyCss).toMatch(
      /(?:^|\n)\s*small\s*\{\s*font-size:\s*max\(var\(--text-data\)\s*,\s*0\.8333em\)\s*;\s*\}/,
    );
  });
});
