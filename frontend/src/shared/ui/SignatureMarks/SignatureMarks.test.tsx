import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SIGNATURE_FX, isBattleRecipe } from "@/domains/game-shell/components/KeyMoments/signatureFx";
import { SIGNATURE_GLYPHS, SignatureGlyph } from "./SignatureMarks";

const MOTION = /(^|\s)_?(bloom|ring|implode|pop|stamp|flash|spin|swallow|wither|rise|arrive|fall|depart|draw|drawOut|fadeIn|fadeOut|glitch)/;

/**
 * One visual language for every faction signature (RULES.md 64.5): every glyph paints, every
 * moving part sits on the shared 12-beat clock (`--at` / `--len`), and every recipe names a glyph.
 */
describe("signature glyphs", () => {
  it.each(SIGNATURE_GLYPHS)("%s paints on the shared clock", (name) => {
    const { container } = render(
      <svg>
        <SignatureGlyph name={name} />
      </svg>,
    );
    const root = container.querySelector(`[data-sig="${name}"]`);
    expect(root).not.toBeNull();
    expect(root!.querySelectorAll("path, circle, rect, line, ellipse").length).toBeGreaterThan(3);
    const moving = [...root!.querySelectorAll<SVGElement>("[class]")].filter((el) =>
      MOTION.test(el.getAttribute("class") ?? ""),
    );
    expect(moving.length).toBeGreaterThan(2);
    for (const el of moving) {
      expect(el.style.getPropertyValue("--at"), el.outerHTML).not.toBe("");
      // A scaling or spinning part never carries its own transform attribute (origin = own box).
      expect(el.getAttribute("transform"), el.outerHTML).toBeNull();
    }
  });

  it("mirrors a battle glyph for the other side", () => {
    const { container } = render(
      <svg>
        <SignatureGlyph name="ambush" mirror />
      </svg>,
    );
    expect(container.querySelector('[data-sig="ambush"]')!.getAttribute("transform")).toBe("scale(-1 1)");
  });

  it("covers every signature recipe, map and battle alike", () => {
    for (const [component, fx] of Object.entries(SIGNATURE_FX)) {
      expect(SIGNATURE_GLYPHS, component).toContain(fx.recipe.mark);
      if (!isBattleRecipe(fx.recipe)) expect(fx.recipe.target, component).toBe("token");
    }
  });
});
