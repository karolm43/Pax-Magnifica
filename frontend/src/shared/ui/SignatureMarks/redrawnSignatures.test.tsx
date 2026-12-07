import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SIGNATURE_FX } from "@/domains/game-shell/components/KeyMoments/signatureFx";
import { MAGEON_HAND, PEACE_PINNAE, PEACE_SHELL, SignatureGlyph } from "./SignatureMarks";

/** T-0134: Peace Accords and Mageon Implants redrawn to the lore motifs (docs/ANIMATIONS_LORE.md). */
const draw = (name: "peace" | "mageon") =>
  render(
    <svg>
      <SignatureGlyph name={name} surface="map" />
    </svg>,
  ).container;
const parts = (root: HTMLElement, name: string) => [...root.querySelectorAll<SVGElement>(`[data-part="${name}"]`)];
const beat = (el: Element) => Number((el as HTMLElement).style.getPropertyValue("--at"));
const end = (el: Element) => beat(el) + Number((el as HTMLElement).style.getPropertyValue("--len"));

describe("Peace Accords: a Xxcha shell closes round the planet, garden fronds unfurl", () => {
  it("two shell halves of marginal scutes close round the planet, its middle stays free", () => {
    const root = draw("peace");
    const halves = parts(root, "shell");
    expect(halves).toHaveLength(2);
    // Every marginal scute once, split between the halves.
    const scutes = halves.map((h) => h.querySelectorAll(":scope > g").length);
    expect(scutes.reduce((a, b) => a + b, 0)).toBe(PEACE_SHELL.scutes);
    expect(scutes[0]).toBe(scutes[1]);
    // They come in from opposite sides and meet together, heavily (ease in-out, no overshoot).
    const tx = halves.map((h) => parseFloat(h.style.getPropertyValue("--tx")));
    expect(Math.sign(tx[0])).toBe(-Math.sign(tx[1]));
    expect(beat(halves[0])).toBe(beat(halves[1]));
    expect(halves[0].style.getPropertyValue("--e")).toContain("e-io");
    // Nothing of the shell lies inside its inner rim: the unit count stays readable.
    expect(PEACE_SHELL.inner).toBeGreaterThanOrEqual(40);
    expect(parts(root, "seam")).toHaveLength(2);
  });

  it("three unequal fern fronds unfurl after the shell has closed, pair by pair", () => {
    const root = draw("peace");
    const fronds = parts(root, "frond");
    expect(fronds).toHaveLength(3);
    // Not a wreath: no two stems mirror each other (a laurel pair is x -> -x of the same curve).
    const stems = fronds.map((f) => f.querySelector("path")!.getAttribute("d")!);
    const mirrored = (d: string) => d.replace(/(-?\d+(\.\d+)?) (-?\d+(\.\d+)?)/g, (_, x, _a, y) => `${-Number(x)} ${y}`);
    for (const d of stems) for (const other of stems) expect(mirrored(d)).not.toBe(other);
    const shellClosed = end(parts(root, "shell")[0]);
    for (const frond of fronds) {
      const leaflets = [...frond.querySelectorAll<SVGElement>('[data-part="leaflet"]')];
      expect(leaflets).toHaveLength(PEACE_PINNAE * 2);
      const starts = leaflets.map(beat);
      expect(Math.min(...starts)).toBeGreaterThanOrEqual(shellClosed);
      expect(starts).toEqual([...starts].sort((a, b) => a - b));
      expect(Math.max(...leaflets.map(end))).toBeLessThanOrEqual(12);
    }
  });

  it("keeps the tone rule and has no olive branch: no pop, no stamp, no flash", () => {
    const root = draw("peace");
    expect(root.querySelector('[class*="pop"], [class*="stamp"], [class*="flash"], [class*="glitch"]')).toBeNull();
    expect(SIGNATURE_FX["abilities:peace_accords"].tier).toBe("A");
    expect(SIGNATURE_FX["abilities:peace_accords"].recipe.mark).toBe("peace");
  });
});

describe("Mageon Implants: the rival's hand slides out of the shadow, one card peels away", () => {
  it("a face-down hand fans out of the shadow and exactly one card is taken", () => {
    const root = draw("mageon");
    // A pool of shadow under the hand and its near lip over the foot of the cards.
    const shadow = parts(root, "shadow");
    expect(shadow).toHaveLength(2);
    expect(shadow[0].querySelector('[class*="shade"]')).not.toBeNull();
    expect(shadow[1].querySelector('[class*="shadeTight"]')).not.toBeNull();
    const taken = parts(root, "taken");
    const kept = parts(root, "kept");
    expect(taken).toHaveLength(1);
    expect(kept).toHaveLength(MAGEON_HAND - 1);
    // The card taken lies on top of the rest of the fan; the lip of the shadow on top of all.
    const order = [...taken[0].parentElement!.children];
    for (const card of kept) expect(order.indexOf(card)).toBeLessThan(order.indexOf(taken[0]));
    expect(order.indexOf(shadow[0])).toBeLessThan(order.indexOf(kept[0]));
    expect(order.indexOf(shadow[1])).toBeGreaterThan(order.indexOf(taken[0]));
    // Face-down only: no text, no unit, no card face (RULES.md 64.1).
    expect(root.querySelector("text, image, [data-unit]")).toBeNull();
  });

  it("the card peels away after the hand is out; the rest sink back; nothing stays", () => {
    const root = draw("mageon");
    const motion = (card: SVGElement) => {
      const fade = card.firstElementChild as SVGElement;
      const move = fade.firstElementChild as SVGElement;
      const slide = move.firstElementChild as SVGElement;
      return { fade, move, slide };
    };
    const taken = motion(parts(root, "taken")[0]);
    const kept = parts(root, "kept").map(motion);
    const handOut = Math.max(...[taken, ...kept].map(({ slide }) => end(slide)));
    expect(beat(taken.move)).toBeLessThan(handOut + 1);
    expect(parseFloat(taken.move.style.getPropertyValue("--ty"))).toBeLessThan(0);
    for (const card of kept) {
      expect(parseFloat(card.move.style.getPropertyValue("--ty"))).toBeGreaterThan(0);
      expect(beat(card.move)).toBeGreaterThan(beat(taken.move));
    }
    // Every card and the shadow are gone by the end of the 12 beats.
    for (const { fade } of [taken, ...kept]) {
      expect(fade.getAttribute("class")).toMatch(/fadeOut/);
      expect(end(fade)).toBeLessThanOrEqual(12);
    }
  });

  it("is quiet: no claw strokes, no halo or ring, no hot light", () => {
    const root = draw("mageon");
    expect(root.querySelector('[class*="draw"], [class*="bloom"], [class*="ring"], [class*="Hot"]')).toBeNull();
    expect(root.querySelector('[class*="pop"], [class*="stamp"], [class*="flash"]')).toBeNull();
    const fx = SIGNATURE_FX["technologies:mi"];
    expect(fx.tier).toBe("B");
    expect(fx.recipe.ms).toBeLessThanOrEqual(1200);
  });
});
