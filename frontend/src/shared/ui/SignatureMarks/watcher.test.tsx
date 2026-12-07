import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SIGNATURE_FX, surfaceRecipe } from "@/domains/game-shell/components/KeyMoments/signatureFx";
import { SignatureGlyph, WATCHER_FLAKES, WATCHER_WING } from "./SignatureMarks";

/**
 * T-0135: the Empyrean Watcher redrawn to the lore motif (docs/ANIMATIONS_LORE.md): the mech's
 * black wing closes over the played card until the card turns to dust. No eye - the Empyrean are
 * faceless. One glyph for the map and the battle window.
 */
const draw = (surface: "map" | "battle") =>
  render(
    <svg>
      <SignatureGlyph name="watcher" surface={surface} owner={{ color: "purple", faction: "empyrean" }} />
    </svg>,
  ).container;
const parts = (root: HTMLElement, name: string) => [...root.querySelectorAll<SVGElement>(`[data-part="${name}"]`)];
const beat = (el: Element) => Number((el as HTMLElement).style.getPropertyValue("--at"));
const end = (el: Element) => beat(el) + Number((el as HTMLElement).style.getPropertyValue("--len"));

describe("Watcher: the black wing closes over the played card, the card turns to dust", () => {
  it.each(["map", "battle"] as const)("on the %s: one wing round the mech's shoulder, one card, its dust", (surface) => {
    const root = draw(surface);
    const wing = parts(root, "wing");
    expect(wing).toHaveLength(1);
    // Membrane and the four finger bones of the Empyrean wing (Procyon's anatomy).
    expect(WATCHER_WING.tips).toHaveLength(4);
    // It turns round its shoulder: the pivot box is centred on the root of the wing.
    const box = wing[0].querySelector("rect")!;
    expect(Number(box.getAttribute("x")) + Number(box.getAttribute("width")) / 2).toBe(0);
    expect(Number(box.getAttribute("y")) + Number(box.getAttribute("height")) / 2).toBe(0);
    expect(box.getAttribute("fill")).toBe("none");
    // A slow, heavy close: ease in-out, no transform attribute on the turning part.
    expect(wing[0].getAttribute("class")).toMatch(/breakOff/);
    expect(wing[0].style.getPropertyValue("--e")).toContain("e-io");
    expect(wing[0].style.getPropertyValue("--rot")).toBe(`${WATCHER_WING.sweep}deg`);
    expect(wing[0].getAttribute("transform")).toBeNull();
    // The mech the wing belongs to, in the owner's colour.
    expect(parts(root, "watcher")[0].querySelector('[data-unit="mf"] [role="img"]')).not.toBeNull();
    expect(parts(root, "card")).toHaveLength(1);
    expect(parts(root, "dust")).toHaveLength(WATCHER_FLAKES.cols * WATCHER_FLAKES.rows);
  });

  it("the card crumbles only once the wing lies over it, and everything is gone by beat 12", () => {
    const root = draw("map");
    const wing = parts(root, "wing")[0];
    const closed = end(wing);
    const dust = parts(root, "dust");
    // The dust starts as the wing settles over the card, never before it has come halfway.
    for (const flake of dust) {
      expect(beat(flake)).toBeGreaterThanOrEqual(beat(wing) + (closed - beat(wing)) / 2);
      expect(end(flake)).toBeLessThanOrEqual(12);
      expect(flake.getAttribute("class")).toMatch(/depart/);
    }
    // The face-up card goes as its dust leaves; the wing and the spent mech fade after it.
    const cardFade = parts(root, "card")[0].firstElementChild as SVGElement;
    expect(cardFade.getAttribute("class")).toMatch(/fadeOut/);
    expect(beat(cardFade)).toBeLessThanOrEqual(Math.min(...dust.map(beat)) + 0.5);
    const watcherFade = parts(root, "watcher")[0].firstElementChild as SVGElement;
    expect(watcherFade.getAttribute("class")).toMatch(/fadeOut/);
    expect(beat(watcherFade)).toBeGreaterThan(closed);
    expect(end(watcherFade)).toBeLessThanOrEqual(12);
  });

  it("has no eye and makes no light: no halo, ring, hot core, pop or flash", () => {
    const root = draw("battle");
    expect(root.querySelector('[class*="bloom"], [class*="ring"], [class*="Hot"]')).toBeNull();
    expect(root.querySelector('[class*="pop"], [class*="stamp"], [class*="flash"], [class*="glitch"]')).toBeNull();
    // The old almond eye was an ellipse/pupil pair; nothing round is drawn at all.
    expect(root.querySelector("circle, ellipse")).toBeNull();
  });

  it("plays the same glyph on both surfaces, tier B", () => {
    const fx = SIGNATURE_FX["units:empyrean_mech"];
    expect(fx.tier).toBe("B");
    const map = surfaceRecipe(fx, false)!;
    const battle = surfaceRecipe(fx, true)!;
    expect(map.mark).toBe("watcher");
    expect(battle.mark).toBe("watcher");
    expect(map.ms).toBeLessThanOrEqual(1200);
    expect(battle.ms).toBeLessThanOrEqual(1200);
  });
});
