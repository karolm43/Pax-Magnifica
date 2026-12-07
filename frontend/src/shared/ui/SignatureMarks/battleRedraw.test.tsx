import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { HULL_REACH } from "@/domains/battle/BattleVolley";
import { SIGNATURE_FX } from "@/domains/game-shell/components/KeyMoments/signatureFx";
import { HYLARIM, MUNITIONS, SignatureGlyph } from "./SignatureMarks";

/** T-0136: J.N.S. Hylarim and Munitions Reserves redrawn to the lore motifs (docs/ANIMATIONS_LORE.md). */
const draw = (name: "hylarim" | "munitions", mirror: boolean) =>
  render(
    <svg>
      <SignatureGlyph name={name} mirror={mirror} owner={{ color: "blue", faction: name === "hylarim" ? "jolnar" : "letnev" }} />
    </svg>,
  ).container;
const parts = (root: Element, name: string) => [...root.querySelectorAll<SVGElement>(`[data-part="${name}"]`)];
const beat = (el: Element) => Number((el as HTMLElement).style.getPropertyValue("--at"));
const end = (el: Element) => beat(el) + Number((el as HTMLElement).style.getPropertyValue("--len"));
/** The first moving element inside a part. */
const motion = (el: Element) => el.querySelector<SVGElement>('[style*="--at"]')!;
const flipped = (root: Element) =>
  (root.querySelector("[data-sig]")!.getAttribute("transform") ?? "").startsWith("scale(-");

describe.each([false, true])("battle redraws (mirror %s)", (mirror) => {
  it("Hylarim: one die burns on the flagship's hull, then ONE lance leaves its hull and splits into three prongs", () => {
    const root = draw("hylarim", mirror);
    expect(flipped(root)).toBe(mirror);
    // The flagship in the owner's colour, at the fleet angle.
    const hull = parts(root, "hull");
    expect(hull).toHaveLength(1);
    const ship = hull[0].querySelector<HTMLElement>('[data-unit="fs"]')!;
    expect(ship.querySelector<HTMLElement>('[role="img"]')!.style.backgroundImage).toContain("blu");
    expect((ship.firstElementChild as HTMLElement).style.transform).toBe("rotate(135deg)");
    // One die, on the hull.
    expect(parts(root, "die")).toHaveLength(1);
    const inHull = (p: { x: number; y: number }) =>
      Math.hypot(
        (p.x - HYLARIM.hull.x) / (HYLARIM.hull.size * HULL_REACH.x),
        (p.y - HYLARIM.hull.y) / (HYLARIM.hull.size * HULL_REACH.y),
      ) <= 1;
    expect(inHull(HYLARIM.die)).toBe(true);
    // One lance: one shaft, three prongs from its end.
    expect(parts(root, "lance")).toHaveLength(1);
    const shaft = parts(root, "shaft");
    expect(shaft).toHaveLength(1);
    const prongs = parts(root, "prong");
    expect(prongs).toHaveLength(3);
    const start = /^M ([-\d.]+) ([-\d.]+)/.exec(shaft[0].querySelector("path")!.getAttribute("d")!)!;
    expect(inHull({ x: Number(start[1]), y: Number(start[2]) })).toBe(true);
    prongs.forEach((prong, k) => {
      const d = prong.querySelector("path")!.getAttribute("d")!;
      expect(d).toMatch(new RegExp(`^M ${HYLARIM.fork.x} ${HYLARIM.fork.y} `));
      // A trident, not an arrowhead: every tine ends running straight towards the enemy.
      const tip = HYLARIM.tips[k];
      expect(d).toMatch(new RegExp(`L ${HYLARIM.fork.x + HYLARIM.bend} ${tip.y} L ${tip.x} ${tip.y}$`));
    });
    // Order: the die burns, then the dish, then the shaft, then the prongs; all within the 12 beats.
    const dieBurn = beat(motion(parts(root, "die")[0]));
    const shaftAt = beat(motion(shaft[0]));
    expect(dieBurn).toBeLessThan(beat(parts(root, "dish")[0]));
    expect(beat(parts(root, "dish")[0])).toBeLessThan(shaftAt);
    for (const prong of prongs) {
      expect(beat(motion(prong))).toBeGreaterThan(shaftAt);
      expect(end(motion(prong))).toBeLessThanOrEqual(12);
    }
  });

  it("Munitions Reserves: two trade goods become two shells that load into the breech; no casings, no dice", () => {
    const root = draw("munitions", mirror);
    expect(flipped(root)).toBe(mirror);
    const coins = parts(root, "coin");
    const shells = parts(root, "shell");
    expect(coins).toHaveLength(2);
    expect(shells).toHaveLength(2);
    expect(parts(root, "breech")).toHaveLength(1);
    expect(parts(root, "casing")).toHaveLength(0);
    expect(root.querySelector("[data-unit]")).toBeNull();
    shells.forEach((shell, i) => {
      const coin = coins[i];
      // The coin is pressed flat before its shell leaves the coin's place.
      const press = coin.querySelector<SVGElement>('[class*="wither"]')!;
      const load = motion(shell);
      expect(beat(press)).toBeLessThan(beat(load));
      expect(parseFloat(load.style.getPropertyValue("--tx"))).toBe(MUNITIONS.coinX - MUNITIONS.shellX);
      // The shell settles in the breech, heavily (ease in-out, no overshoot), before the end.
      expect(load.style.getPropertyValue("--e")).toContain("e-io");
      expect(end(load)).toBeLessThanOrEqual(12);
      expect(shell.getAttribute("transform")).toBe(`translate(${MUNITIONS.shellX} ${MUNITIONS.lanes[i]})`);
    });
    expect(MUNITIONS.shellX).toBeLessThan(MUNITIONS.breechX);
  });
});

describe("battle redraws keep the tone rule (T-0136)", () => {
  it.each(["hylarim", "munitions"] as const)("%s: no pop, stamp, flash or glitch; tier B, 1200 ms", (name) => {
    const root = draw(name, false);
    expect(root.querySelector('[class*="pop"], [class*="stamp"], [class*="flash"], [class*="glitch"]')).toBeNull();
    const fx = SIGNATURE_FX[name === "hylarim" ? "units:jolnar_flagship" : "abilities:munitions"];
    expect(fx.tier).toBe("B");
    expect(fx.recipe.ms).toBe(1200);
    expect(fx.recipe.mark).toBe(name);
  });
});
