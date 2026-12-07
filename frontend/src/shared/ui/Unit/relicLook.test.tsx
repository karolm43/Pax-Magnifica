/**
 * The PAX relic look (T-0178): Tyrant's Lament and Plenary Orbital get the obsidian hull class, the
 * relic aura and the owner band on the `Unit` root; every other unit gets none of it. The aura's
 * only motion is a slow opacity breath that stops under reduced motion (tone rule,
 * docs/ANIMATIONS.md).
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { render } from "@testing-library/react";
import { Unit } from "@/shared/ui/Unit";
import look from "./overlays/RelicLook.module.css";

const RELICS = ["tyrantslament", "plenaryorbital"] as const;
const root = (container: HTMLElement) => container.firstElementChild as HTMLElement;

/** The stylesheet without comments, so prose never satisfies a rule. */
function css(file: string): string {
  return readFileSync(resolve(__dirname, "overlays", file), "utf-8").replace(/\/\*[\s\S]*?\*\//g, "");
}

describe("relic look on the Unit root (T-0178)", () => {
  it("gives both relics the obsidian class, the aura and the owner band", () => {
    for (const id of RELICS) {
      const { container, unmount } = render(<Unit unitType={id} colorAlias="blk" />);
      const el = root(container);
      expect(el.classList.contains(look.relic), id).toBe(true);
      const aura = el.querySelector("[data-relic-aura]");
      expect(aura, id).not.toBeNull();
      expect(aura!.getAttribute("aria-hidden"), id).toBe("true");
      // The band is an SVG seal: the owner band between a light and a dark hairline.
      const ring = el.querySelector("svg[data-relic-ring]");
      expect(ring, id).not.toBeNull();
      expect(ring!.querySelectorAll("circle"), id).toHaveLength(3);
      // Aura and ring are drawn before the hull, so the hull sits on them.
      const sprite = el.querySelector('[role="img"]')!;
      expect(aura!.compareDocumentPosition(sprite) & Node.DOCUMENT_POSITION_FOLLOWING, id).toBeTruthy();
      unmount();
    }
  });

  it("keeps the hull an image for assistive tech while the look stays decorative", () => {
    const { getByRole } = render(<Unit unitType="tyrantslament" colorAlias="bld" alt="Tyrant's Lament" />);
    expect(getByRole("img", { name: "Tyrant's Lament" })).toBeTruthy();
  });

  it("leaves normal units without the look", () => {
    for (const unitType of ["dn", "ws", "fs", "sd", "gf"]) {
      const { container, unmount } = render(<Unit unitType={unitType} colorAlias="blk" />);
      const el = root(container);
      expect(el.classList.contains(look.relic), unitType).toBe(false);
      expect(el.querySelector("[data-relic-aura]"), unitType).toBeNull();
      expect(el.querySelector("[data-relic-ring]"), unitType).toBeNull();
      unmount();
    }
  });
});

describe("relic look stylesheet (T-0178)", () => {
  const lookCss = css("RelicLook.module.css");
  const ringCss = css("RelicOwnerRing.module.css");

  it("stops the aura under reduced motion and leaves it standing", () => {
    const block = lookCss.slice(lookCss.indexOf("@media (prefers-reduced-motion: reduce)"));
    expect(block.length).toBeLessThan(lookCss.length);
    expect(block).toMatch(/\.aura\s*{[^}]*animation:\s*none/);
    expect(block).toMatch(/\.aura\s*{[^}]*opacity:\s*0\.\d+/);
  });

  it("breathes slowly with opacity only: no hue cycling, no transform pop", () => {
    const keyframes = lookCss.match(/@keyframes relicAura\s*{[\s\S]*?}\s*}/)?.[0] ?? "";
    expect(keyframes).not.toBe("");
    expect(keyframes).not.toMatch(/transform|filter|hue-rotate|scale/);
    const seconds = Number(lookCss.match(/animation:\s*relicAura\s+([\d.]+)s/)?.[1]);
    expect(seconds).toBeGreaterThanOrEqual(6);
    expect(lookCss + ringCss).not.toMatch(/hue-rotate/);
  });

  it("never animates the hull, so the battle window's hit and death filters stay in charge", () => {
    const hull = lookCss.match(/\.relic :global\(\.unit-sprite\)\s*{[^}]*}/)?.[0] ?? "";
    expect(hull).toContain("filter:");
    expect(hull).not.toContain("animation");
    expect(ringCss).not.toContain("@keyframes");
  });

  it("gives the Plenary Orbital a stronger relic-gold peak and a dark under-halo (T-0193)", () => {
    const peak = (rule: string) =>
      Math.max(...[...rule.matchAll(/rgb\(var\(--relic-glow\) \/ ([\d.]+)\)/g)].map((m) => Number(m[1])));
    const shared = lookCss.match(/\n\.aura\s*{[^}]*}/)?.[0] ?? "";
    const orbital = lookCss.match(/\.relic\[data-relic="plenaryorbital"\] > \.aura\s*{[\s\S]*?;\s*}/)?.[0] ?? "";
    expect(shared).not.toBe("");
    expect(orbital).not.toBe("");
    expect(peak(orbital)).toBeGreaterThan(peak(shared));
    // The contrast lever is a near-black band, never another hue.
    expect(orbital).toMatch(/rgb\(\s*\d{1,2} \d{1,2} \d{1,2} \/ 0\.[1-9]\d*\)/);
    expect(orbital).not.toMatch(/animation|hue-rotate|filter/);
    // The Tyrant keeps the shared aura: the override names the Orbital only.
    expect(lookCss).not.toMatch(/data-relic="tyrantslament"/);
  });

  it("keeps the Orbital still under reduced motion too: its override adds no animation", () => {
    const block = lookCss.slice(lookCss.indexOf("@media (prefers-reduced-motion: reduce)"));
    expect(block).toMatch(/\.aura\s*{[^}]*animation:\s*none/);
    const beforeMedia = lookCss.slice(0, lookCss.indexOf("@media"));
    expect(beforeMedia.match(/animation:/g)).toHaveLength(1);
  });

  it("paints the band in the owner's colour and the aura in the relic signal, not a player colour", () => {
    expect(ringCss).toMatch(/\.band\s*{[^}]*stroke:\s*rgb\(var\(--owner-rgb/);
    expect(lookCss).toContain("--relic-glow: var(--ds-sig-relic");
  });
});
