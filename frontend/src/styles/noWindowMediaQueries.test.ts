import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, resolve } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * T-0714: CSS window media queries compare the raw window, ignoring the
 * UI-scale `zoom` on `<html>`. Breakpoints must follow the scaled layout
 * size instead: `state/uiScale.ts` writes `data-lw-*` / `data-lh-*`
 * attributes on `<html>` and stylesheets select them, e.g.
 * `:where(:global(html[data-lw-max-1400])) .x`. This guard fails if any
 * `@media` segment with a width/height window feature comes back.
 *
 * Every comma-separated query and every top-level `and` segment is checked
 * on its own, so an allowlisted segment cannot hide a dimension segment
 * (e.g. `(hover: hover) and (max-width: 900px)`). The allowlist covers print
 * media, viewport-type media and OS preference / input capability queries.
 */
const ALLOWED_MEDIA: readonly RegExp[] = [
  /^(?:only |not )?(?:all|print|screen|speech)$/,
  /^prefers-[a-z-]+\s*:/,
  /^hover\s*:\s*hover$/,
  /^pointer\s*:\s*fine$/,
];

/** Window-dimension features: `min-width`, `max-height`, range syntax `width > 900px`, `device-width`. */
const WINDOW_DIMENSION = /\b(?:min-|max-)?(?:device-)?(?:width|height)\b/i;

/** Strip surrounding parentheses and normalise whitespace/case for allowlist tests. */
function normalizeSegment(segment: string): string {
  let text = segment.trim();
  while (text.startsWith("(") && text.endsWith(")")) {
    text = text.slice(1, -1).trim();
  }
  return text.replace(/\s+/g, " ").toLowerCase();
}

/** Split a media query list on top-level commas (outside parentheses and strings). */
function splitMediaList(query: string): string[] {
  const parts: string[] = [];
  let start = 0;
  let depth = 0;
  let quote: string | null = null;
  for (let i = 0; i < query.length; i += 1) {
    const ch = query[i];
    if (quote) {
      if (ch === "\\") i += 1;
      else if (ch === quote) quote = null;
      continue;
    }
    if (ch === '"' || ch === "'") quote = ch;
    else if (ch === "(") depth += 1;
    else if (ch === ")") depth = Math.max(0, depth - 1);
    else if (ch === "," && depth === 0) {
      parts.push(query.slice(start, i));
      start = i + 1;
    }
  }
  parts.push(query.slice(start));
  return parts;
}

/** Split one media query on top-level `and` keywords (outside parentheses). */
function splitAndSegments(query: string): string[] {
  const parts: string[] = [];
  let start = 0;
  let depth = 0;
  for (let i = 0; i < query.length; i += 1) {
    const ch = query[i];
    if (ch === "(") depth += 1;
    else if (ch === ")") depth = Math.max(0, depth - 1);
    else if (depth === 0 && /[a-z]/i.test(ch)) {
      const before = i === 0 ? " " : query[i - 1];
      const after = query[i + 3] ?? " ";
      if (
        query.slice(i, i + 3).toLowerCase() === "and" &&
        /\s/.test(before) &&
        /\s/.test(after)
      ) {
        parts.push(query.slice(start, i));
        start = i + 3;
        i += 2;
      }
    }
  }
  parts.push(query.slice(start));
  return parts;
}

function isOffendingSegment(segment: string): boolean {
  const normalized = normalizeSegment(segment);
  if (normalized === "") return false;
  if (ALLOWED_MEDIA.some((re) => re.test(normalized))) return false;
  return WINDOW_DIMENSION.test(normalized);
}

/** True when any comma-separated query or `and` segment uses a window width/height feature. */
function isWindowMediaQuery(params: string): boolean {
  return splitMediaList(params).some((query) =>
    splitAndSegments(query).some((segment) => isOffendingSegment(segment)),
  );
}

/** All `@media` query strings in a stylesheet, comments removed, case/space-insensitive `@media`. */
function mediaQueries(css: string): string[] {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, "");
  const queries: string[] = [];
  for (const match of text.matchAll(/@media(?![\w-])\s*([^{]+)\{/gi)) {
    queries.push(match[1].trim());
  }
  return queries;
}

function cssFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) return cssFiles(full);
    return full.endsWith(".css") ? [full] : [];
  });
}

const sourceRoot = resolve(__dirname, "..");

/** Relative path with forward slashes, so offenders read the same on every OS. */
function key(file: string): string {
  return relative(sourceRoot, file).split("\\").join("/");
}

describe("no window-dimension media queries (T-0714)", () => {
  it("every stylesheet uses the layout-size attributes, not width/height @media", () => {
    const files = cssFiles(sourceRoot);
    expect(files.length).toBeGreaterThan(100);
    const offenders: string[] = [];
    for (const file of files) {
      const css = readFileSync(file, "utf-8");
      for (const query of mediaQueries(css)) {
        if (isWindowMediaQuery(query)) offenders.push(`${key(file)}: @media ${query}`);
      }
    }
    expect(offenders).toEqual([]);
  });

  it("flags a restored width/height query and allows print and prefers-* queries", () => {
    expect(isWindowMediaQuery("(max-width: 1400px)")).toBe(true);
    expect(isWindowMediaQuery("(min-width: 48em) and (max-width: 1750px)")).toBe(true);
    expect(isWindowMediaQuery("(max-height: 900px)")).toBe(true);
    expect(isWindowMediaQuery("(1100px < width <= 1366px)")).toBe(true);
    expect(isWindowMediaQuery("(width >= 900px)")).toBe(true);
    expect(isWindowMediaQuery("screen and (max-width: 900px)")).toBe(true);

    expect(isWindowMediaQuery("(prefers-reduced-motion: reduce)")).toBe(false);
    expect(isWindowMediaQuery("(prefers-reduced-motion: no-preference)")).toBe(false);
    expect(isWindowMediaQuery("print")).toBe(false);
    expect(isWindowMediaQuery("screen")).toBe(false);
    expect(isWindowMediaQuery("(hover: hover) and (pointer: fine)")).toBe(false);
  });

  it("checks every comma and `and` segment; an allowlisted segment cannot hide a window query", () => {
    expect(isWindowMediaQuery("(hover: hover) and (max-width: 900px)")).toBe(true);
    expect(isWindowMediaQuery("(max-width: 900px), print")).toBe(true);
    expect(isWindowMediaQuery("print, (max-width: 900px)")).toBe(true);
    expect(isWindowMediaQuery("(prefers-reduced-motion: reduce) and (min-width: 48em)")).toBe(true);
    expect(isWindowMediaQuery("screen and (max-height: 800px), (prefers-color-scheme: dark)")).toBe(
      true,
    );
    expect(isWindowMediaQuery("(prefers-reduced-motion: reduce), print")).toBe(false);
    expect(isWindowMediaQuery("screen and (prefers-color-scheme: dark)")).toBe(false);
  });

  it("extracts @media queries case-insensitively and without a space, ignoring comments", () => {
    const css = `
      /* @media (max-width: 1400px) { .x {} } */
      @media (max-width: 900px) { .a {} }
      @media(prefers-reduced-motion: reduce){ .b{} }
      @MEDIA (max-height: 800px) { .c {} }
    `;
    expect(mediaQueries(css)).toEqual([
      "(max-width: 900px)",
      "(prefers-reduced-motion: reduce)",
      "(max-height: 800px)",
    ]);
  });
});
