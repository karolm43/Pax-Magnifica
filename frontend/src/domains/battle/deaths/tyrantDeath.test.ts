/**
 * Tyrant's Lament death (T-0180; slot and class `tyrant` from T-0177). The relic does not explode: it
 * goes dark, its aura is cut, it streaks into a slit ahead of its bow and the slit closes - inside
 * `DYING_MS`, nothing left after it, nothing drawn under reduced motion.
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { createElement } from "react";
import { render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DYING_MS } from "../useBattleFx";

const played = vi.hoisted(() => [] as Array<{ name: string; at: number }>);
vi.mock("../battleSound", async (orig) => ({
  ...(await orig<typeof import("../battleSound")>()),
  playBattleSound: (name: string) => played.push({ name, at: Date.now() }),
}));

const { HEAVY_DEATHS, heavyDeathClassOf, heavyDeathOf, scheduleHeavyDeathSounds } = await import("./index");
const { tyrantDeath } = await import("./TyrantDeath");
const { dreadnoughtDeath } = await import("./DreadnoughtDeath");
const { warSunDeath } = await import("./WarSunDeath");
const { flagshipDeath } = await import("./FlagshipDeath");

const strip = (css: string) => css.replace(/\r\n/g, "\n").replace(/\/\*[\s\S]*?\*\//g, "");
const read = (file: string) => strip(readFileSync(resolve(__dirname, file), "utf8"));
const tyCss = read("TyrantDeath.module.css");

function block(css: string, head: string): string {
  const from = css.indexOf(head);
  expect(from, head).toBeGreaterThanOrEqual(0);
  let depth = 0;
  for (let j = css.indexOf("{", from); j < css.length; j += 1) {
    if (css[j] === "{") depth += 1;
    else if (css[j] === "}" && --depth === 0) return css.slice(from, j + 1);
  }
  return "";
}

/** Body of the first top-level rule `selector { ... }`. */
function rule(css: string, selector: string): string {
  const at = css.indexOf(`\n${selector} {`);
  expect(at, selector).toBeGreaterThanOrEqual(0);
  const open = css.indexOf("{", at);
  return css.slice(open + 1, css.indexOf("}", open));
}

/** [start, end] in seconds of `animation: name <dur>s ... calc(<delay>s + var(--die-delay, 0ms))`. */
function span(body: string): [number, number] {
  const m = body.match(/animation:\s*[\w-]+\s+([\d.]+)s[^;]*calc\(([\d.]+)s \+ var\(--die-delay, 0ms\)\)/);
  expect(m, body).not.toBeNull();
  return [Number(m![2]), Number(m![2]) + Number(m![1])];
}

const HULL = ".dying [data-relic]";
// The owner ring (T-0177) and the halo (T-0178) are cut by one rule; `rule()` finds its last line.
const RING = ".dying[data-dying] [data-relic] [data-relic-ring]";
const AURA = ".dying[data-dying] [data-relic] [data-relic-aura]";
const LAYERS = [".rift", ".course"];
const hullAt = () => Number(rule(tyCss, ".dying").match(/--death-hull-at: ([\d.]+)s/)![1]);

describe("Tyrant's Lament death recipe (T-0180)", () => {
  it("the relic picks its own recipe, unlike the other three heavy deaths", () => {
    expect(heavyDeathClassOf("tyrantslament")).toBe("tyrant");
    expect(HEAVY_DEATHS.tyrant).toBe(tyrantDeath);
    expect(heavyDeathOf("tyrantslament")).toEqual({ kind: "tyrant", recipe: tyrantDeath });
    for (const other of [dreadnoughtDeath, warSunDeath, flagshipDeath]) {
      expect(tyrantDeath.shipClass).not.toBe(other.shipClass);
      expect(tyrantDeath.Layers).not.toBe(other.Layers);
    }
    // No fireball and no shock ring: the only heavy death that does not use the heavy explosion.
    for (const other of [dreadnoughtDeath, warSunDeath, flagshipDeath]) {
      expect(other.sounds.map((c) => c.sound)).toContain("explosionHeavy");
    }
    expect(tyrantDeath.sounds.map((c) => c.sound)).not.toContain("explosionHeavy");
    expect(tyrantDeath.sounds.map((c) => c.sound)).not.toContain("explosion");
    expect(tyCss).not.toMatch(/blast|fireball|ring\s*\{|border:/i);
  });

  it("goes dark, the aura is cut, the slit opens, then the hull goes into it and the slit closes", () => {
    const [foldStart, foldEnd] = span(rule(tyCss, HULL));
    const [auraStart] = span(rule(tyCss, AURA));
    expect(tyCss).toContain(`${RING},\n${AURA} {`);
    const [riftStart, riftEnd] = span(rule(tyCss, ".rift"));
    const [courseStart] = span(rule(tyCss, ".course"));
    expect(foldStart).toBeCloseTo(1.1, 5);
    // The aura goes and the slit opens while the hull is still in place...
    expect(auraStart).toBeGreaterThan(foldStart);
    expect(riftStart).toBeLessThan(foldEnd);
    // ...the hull is inside the slit when the shared flash-out takes the pips and tag...
    expect(foldEnd).toBeCloseTo(hullAt(), 5);
    expect(courseStart).toBeLessThan(hullAt());
    // ...and the slit is the last thing on screen.
    expect(riftEnd).toBeGreaterThan(hullAt());
    // The stretch runs along the keel in the art frame (art faces north-west) and ends at opacity 0.
    const fold = block(tyCss, "@keyframes tyFold {");
    expect(fold).toMatch(/rotate\(-135deg\) scale\([\d.]+, [\d.]+\) rotate\(135deg\)/);
    expect(fold).toMatch(/100% \{[^}]*opacity: 0;/);
  });

  it("nothing starts before the hit and everything ends within DYING_MS", () => {
    const spans = [HULL, AURA, ...LAYERS].map((s) => span(rule(tyCss, s)));
    for (const [start] of spans) expect(start).toBeGreaterThanOrEqual(1.1);
    const ends = [...spans.map(([, end]) => end), hullAt() + 0.2]; // + the shared unitFlashOut
    expect(Math.round(Math.max(...ends) * 1000)).toBe(DYING_MS);
    expect(Math.round(span(rule(tyCss, ".rift"))[1] * 1000)).toBe(DYING_MS);
    expect(tyrantDeath.endMs).toBe(DYING_MS);
    for (const cue of tyrantDeath.sounds) {
      expect(cue.at).toBeGreaterThanOrEqual(1100);
      expect(cue.at).toBeLessThan(DYING_MS);
    }
  });

  it("every animated layer respects the stagger (--die-delay)", () => {
    const decls = tyCss.match(/animation: ty\w+[^;]*;/g) ?? [];
    expect(decls.length).toBe(4);
    for (const d of decls) expect(d).toContain("+ var(--die-delay, 0ms))");
  });

  it("nothing is left after: every layer fades to 0, no smoke, no debris, no loop", () => {
    for (const name of ["tyFold", "tyAuraCut", "tyRift", "tyCourse"]) {
      expect(block(tyCss, `@keyframes ${name} {`), name).toMatch(/100% \{[^}]*opacity: 0;/);
    }
    expect(tyCss).not.toMatch(/smoke|debris|infinite|hue-rotate/i);
  });

  it("reduced motion: nothing drawn, the hull and aura do not move - the relic is just gone", () => {
    const reduced = block(tyCss, "@media (prefers-reduced-motion: reduce) {");
    for (const s of [HULL, RING, AURA, ...LAYERS]) expect(reduced).toContain(s);
    expect(reduced).toMatch(/animation: none;/);
    expect(reduced).toMatch(/\.rift,\s*\.course \{\s*display: none;/);
  });

  it("draws its two layers, hidden from assistive tech", () => {
    const { Layers } = tyrantDeath;
    const { container } = render(createElement(Layers, { shipId: "tyrantslament-0" }));
    expect(container.querySelector("[data-ty-rift]")).not.toBeNull();
    expect(container.querySelector("[data-ty-course]")).not.toBeNull();
    for (const el of container.querySelectorAll("span")) expect(el.getAttribute("aria-hidden")).toBe("true");
  });
});

describe("Tyrant's Lament death sounds (T-0180)", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    played.length = 0;
  });
  afterEach(() => vi.useRealTimers());

  it("two dull impacts and the drive leaving, shifted by the stagger", () => {
    const start = Date.now();
    scheduleHeavyDeathSounds(tyrantDeath, 0.5, 280);
    vi.advanceTimersByTime(5000);
    expect(played.map((p) => [p.name, p.at - start])).toEqual([
      ["impact", 1380],
      ["impact", 1540],
      ["retreat", 2130],
    ]);
  });
});
