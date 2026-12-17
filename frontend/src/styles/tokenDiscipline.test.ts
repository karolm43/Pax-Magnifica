import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * T-0670: one gold, one type system, and a ratchet that keeps them single.
 *
 * Scans every non-test source file under `frontend/src` and fails on:
 *  (a) a gold literal from the ticket list outside `ds/tokens.css`;
 *  (b) a custom property whose name contains gold/brass/cta, defined outside
 *      `ds/tokens.css`, whose value is not a `var(--ds-...)` alias;
 *  (c) a literal font-family name outside the font/token definitions and the
 *      brand exception files (`shared/ui/Logo.*`, `pages/home/BootOpening.*`);
 *  (d) more raw `#hex` / `rgb(` literals per file than recorded in
 *      `rawColourBaseline.json` (ratchet: may go down, never up; new files start at 0).
 */

interface SourceFile {
  path: string;
  rel: string;
  kind: "css" | "ts";
}

function sourceFiles(dir: string): SourceFile[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) return sourceFiles(full);
    if (/(^|\.)(test|spec)\.[tj]sx?$/.test(name)) return [];
    const rel = full.slice(srcDir.length + 1).replace(/\\/g, "/");
    if (full.endsWith(".css")) return [{ path: full, rel, kind: "css" as const }];
    if (full.endsWith(".ts") || full.endsWith(".tsx")) return [{ path: full, rel, kind: "ts" as const }];
    return [];
  });
}

const srcDir = resolve(__dirname, "..");
const files = sourceFiles(srcDir);
const stripBlockComments = (text: string) => text.replace(/\/\*[\s\S]*?\*\//g, "");

const GOLD_LITERAL =
  /#(?:d6b25e|e2bf6c|e8c97a|e9c46a|fca22b|ffd34a)\b|\b(?:214\s+178\s+94|233\s+196\s+106|252\s+162\s+43|234\s+179\s+8)\b/i;

const FONT_DEFINITION_FILES = new Set(["styles/fonts.css", "styles/typography.css", "ds/tokens.css"]);
const isBrandException = (rel: string) =>
  rel.startsWith("shared/ui/Logo.") || rel.startsWith("pages/home/BootOpening.");

const GENERIC_FAMILIES = new Set([
  "serif", "sans-serif", "monospace", "cursive", "fantasy",
  "system-ui", "ui-monospace", "ui-serif", "ui-sans-serif", "ui-rounded",
  "inherit", "initial", "unset", "revert", "revert-layer",
]);

/** Remove every `var(...)` call (nested parentheses safe), leaving literal families. */
function stripVarCalls(value: string): string {
  let out = "";
  let i = 0;
  while (i < value.length) {
    if (value.startsWith("var(", i)) {
      let depth = 1;
      i += 4;
      while (i < value.length && depth > 0) {
        if (value[i] === "(") depth++;
        else if (value[i] === ")") depth--;
        i++;
      }
    } else {
      out += value[i];
      i++;
    }
  }
  return out;
}

function literalFamilyNames(value: string): string[] {
  const rest = stripVarCalls(value).replace(/["']/g, "");
  return rest
    .split(",")
    .map((part) => part.trim().toLowerCase())
    .filter(Boolean)
    .filter((part) => !GENERIC_FAMILIES.has(part) && /^[a-z][\w -]*$/.test(part));
}

function rawColourCount(text: string): number {
  const hex = text.match(/#[0-9a-fA-F]{3,8}\b/g)?.length ?? 0;
  const rgb = text.match(/\brgba?\((?!\s*var\()/g)?.length ?? 0;
  return hex + rgb;
}

function readBaseline(): Record<string, number> {
  const raw: unknown = JSON.parse(readFileSync(resolve(__dirname, "rawColourBaseline.json"), "utf-8"));
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    throw new Error("rawColourBaseline.json must be a { path: count } object");
  }
  return raw as Record<string, number>;
}

const rawCounts: Record<string, number> = {};
for (const { path, rel } of files) {
  const count = rawColourCount(readFileSync(path, "utf-8"));
  if (count > 0) rawCounts[rel] = count;
}

describe("token discipline (T-0670)", () => {
  it("(a) no gold literal outside ds/tokens.css", () => {
    const offenders: string[] = [];
    for (const { path, rel } of files) {
      if (rel === "ds/tokens.css") continue;
      readFileSync(path, "utf-8").split(/\r?\n/).forEach((line, i) => {
        if (GOLD_LITERAL.test(line)) offenders.push(`${rel}:${i + 1} ${line.trim()}`);
      });
    }
    expect(offenders).toEqual([]);
  });

  it("(b) gold/brass/cta custom properties outside ds/tokens.css alias a --ds-* token", () => {
    const offenders: string[] = [];
    const def = /(--[\w-]*(?:gold|brass|cta)[\w-]*)\s*:\s*([^;{}]+)/gi;
    for (const { path, rel } of files) {
      if (rel === "ds/tokens.css") continue;
      const text = stripBlockComments(readFileSync(path, "utf-8"));
      for (const m of text.matchAll(def)) {
        const value = m[2].replace(/\s+/g, " ").trim();
        if (!/^var\(--ds-[\w-]+\)$/.test(value)) {
          const line = text.slice(0, m.index).split(/\r?\n/).length;
          offenders.push(`${rel}:${line} ${m[1]}: ${value}`);
        }
      }
    }
    expect(offenders).toEqual([]);
  });

  it("(c) no literal font-family name outside font definitions and brand exceptions", () => {
    const offenders: string[] = [];
    for (const { path, rel, kind } of files) {
      if (FONT_DEFINITION_FILES.has(rel) || isBrandException(rel)) continue;
      const text = stripBlockComments(readFileSync(path, "utf-8"));
      if (kind === "css") {
        for (const m of text.matchAll(/font-family\s*:\s*([^;{}]+)/gi)) {
          const names = literalFamilyNames(m[1]);
          if (names.length) {
            const line = text.slice(0, m.index).split(/\r?\n/).length;
            offenders.push(`${rel}:${line} font-family: ${m[1].trim()} (${names.join(", ")})`);
          }
        }
      } else {
        for (const m of text.matchAll(/fontFamily\s*:\s*(["'`])([^"'`]+)\1/g)) {
          const value = m[2].trim();
          if (value.startsWith("var(")) continue;
          const names = literalFamilyNames(value);
          if (names.length) {
            const line = text.slice(0, m.index).split(/\r?\n/).length;
            offenders.push(`${rel}:${line} fontFamily: ${value}`);
          }
        }
      }
    }
    expect(offenders).toEqual([]);
  });

  it("(d) raw colour literals never outgrow rawColourBaseline.json", () => {
    const baseline = readBaseline();
    const excess = Object.entries(rawCounts)
      .filter(([rel, count]) => count > (baseline[rel] ?? 0))
      .map(([rel, count]) => `${rel}: ${count} raw colours > baseline ${baseline[rel] ?? 0}`);
    expect(
      excess,
      `Raw colour count grew. Replace literals with tokens; a new file starts at 0. If this is ` +
        `a deliberate new token in ds/tokens.css, raise rawColourBaseline.json.\n${excess.join("\n")}`,
    ).toEqual([]);
  });

  it("(e) lore serif is the readable Georgia stack, not Ambroise Firmin (T-0674)", () => {
    const css = stripBlockComments(readFileSync(resolve(srcDir, "ds/tokens.css"), "utf-8"));
    const value = (name: string) => new RegExp(`${name}\\s*:\\s*([^;]+);`).exec(css)?.[1].trim() ?? "";
    const serif = value("--ds-font-serif");
    expect(serif).not.toBe("");
    expect(serif).not.toMatch(/ambroise/i);
    expect(serif).toMatch(/^Georgia,\s*"Palatino Linotype",\s*"Book Antiqua",\s*serif$/);
    const glyph = value("--ds-font-glyph");
    expect(glyph).toBe('"Lazaxian", var(--ds-font-serif)');
  });

  it("(e) GlyphText uses the glyph token for the script and the serif token for the translation (T-0674)", () => {
    const text = stripBlockComments(readFileSync(resolve(srcDir, "domains/setup/GlyphText.module.css"), "utf-8"));
    const family = (selector: string) =>
      new RegExp(`\\.${selector}\\s*\\{[^}]*font-family:\\s*([^;]+);`).exec(text)?.[1].trim() ?? "";
    expect(family("glyph")).toBe("var(--ds-font-glyph)");
    expect(family("front")).toBe("var(--ds-font-glyph)");
    expect(family("plain")).toBe("var(--ds-font-serif)");
  });

  it("(f) brand and gothic heading tokens restore the pre-T-0670 stacks (T-0675)", () => {
    const css = stripBlockComments(readFileSync(resolve(srcDir, "ds/tokens.css"), "utf-8"));
    const value = (name: string) => new RegExp(`${name}\\s*:\\s*([^;]+);`).exec(css)?.[1].trim() ?? "";
    const brand = value("--ds-font-brand");
    expect(brand).not.toBe("");
    expect(brand).toMatch(/^"Ambroise Firmin"/);
    expect(brand).toBe('"Ambroise Firmin", var(--ds-font-display), serif');
    expect(value("--ds-font-heading-gothic")).toBe('"Handel Gothic", var(--ds-font-display), sans-serif');
    expect(value("--ds-font-heading-gothic-brand")).toBe(
      '"Handel Gothic", "Ambroise Firmin", var(--ds-font-display), sans-serif',
    );
  });

  it("(f) the main-menu CUSTODIAN ENGINE title uses the brand token (T-0675)", () => {
    const text = stripBlockComments(readFileSync(resolve(srcDir, "pages/StartScreen.module.css"), "utf-8"));
    const family = /\.menuTitle\s*\{[^}]*font-family:\s*([^;]+);/.exec(text)?.[1].trim() ?? "";
    expect(family).toBe("var(--ds-font-brand)");
  });

  it("(d) prints how to lower the raw-colour baseline", () => {
    const baseline = readBaseline();
    const rels = new Set([...Object.keys(baseline), ...Object.keys(rawCounts)]);
    const lowerable = [...rels].filter((rel) => (rawCounts[rel] ?? 0) < (baseline[rel] ?? 0));
    if (lowerable.length) {
      const next: Record<string, number> = {};
      for (const rel of Object.keys(rawCounts).sort()) next[rel] = rawCounts[rel];
      console.info(
        `rawColourBaseline.json can be lowered for: ${lowerable.join(", ")}\n` +
          `Next baseline:\n${JSON.stringify(next, null, 2)}`,
      );
    }
  });
});
