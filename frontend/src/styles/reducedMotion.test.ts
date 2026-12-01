import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, resolve } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * Stylesheets whose animations are already switched off by an ANCESTOR rule, so they
 * need no block of their own. Each entry states why - an entry without a reason is a
 * bug, and an entry for a file that grows its own block fails the second test.
 */
const COVERED_BY_ANCESTOR: Record<string, string> = {
  "domains/map/components/layers/HeroFxMarks.module.css":
    "marks render inside HeroBoardFxLayer, whose `.layer *` rule neutralises every animation",
  "domains/map/components/layers/CrimsonFx.module.css":
    "marks render inside HeroBoardFxLayer, whose `.layer *` rule neutralises every animation",
};

function cssFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) return cssFiles(full);
    return full.endsWith(".css") ? [full] : [];
  });
}

/** CSS without comments - a stylesheet may mention `@keyframes` in prose. */
function rules(css: string): string {
  return css.replace(/\/\*[\s\S]*?\*\//g, "");
}

const sourceRoot = resolve(__dirname, "..");

/** Relative path with forward slashes, so the allow list reads the same on every OS. */
function key(file: string): string {
  return relative(sourceRoot, file).split("\\").join("/");
}

/**
 * Audit rule: animation never ignores the OS "reduce motion" setting. Anything animated
 * either switches itself off under `prefers-reduced-motion` or sits under an ancestor
 * that does (see the allow list).
 */
describe("reduced motion", () => {
  it("every stylesheet with @keyframes respects prefers-reduced-motion", () => {
    const offenders: string[] = [];
    for (const file of cssFiles(sourceRoot)) {
      const css = rules(readFileSync(file, "utf-8"));
      if (!css.includes("@keyframes")) continue;
      if (css.includes("prefers-reduced-motion")) continue;
      const name = key(file);
      if (COVERED_BY_ANCESTOR[name]) continue;
      offenders.push(name);
    }
    expect(offenders).toEqual([]);
  });

  it("the allow list has no stale entries", () => {
    for (const [name, reason] of Object.entries(COVERED_BY_ANCESTOR)) {
      const file = join(sourceRoot, name);
      expect(existsSync(file), `${name} no longer exists`).toBe(true);
      expect(reason.trim().length, `${name} needs a reason`).toBeGreaterThan(10);
      expect(
        rules(readFileSync(file, "utf-8")).includes("prefers-reduced-motion"),
        `${name} has its own reduced-motion block now - drop it from the allow list`,
      ).toBe(false);
    }
  });
});
