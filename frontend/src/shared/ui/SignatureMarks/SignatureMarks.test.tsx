import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { SIGNATURE_FX, isBattleRecipe } from "@/domains/game-shell/components/KeyMoments/signatureFx";
import { MAP_GLYPH_SCALE, SIGNATURE_GLYPHS, SignatureGlyph } from "./SignatureMarks";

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

  it.each([
    ["starforge", ["ff", "ff"]],
    ["orbitaldrop", ["gf", "gf"]],
    ["mitosis", ["gf"]],
    ["liberate", ["gf"]],
    ["reclamation", ["pd", "sd"]],
    ["sleeper", ["pd"]],
    ["foresight", ["ca"]],
  ] as const)("%s shows the game's own units in the owner's colour", (name, units) => {
    const { container, getAllByRole } = render(
      <svg>
        <SignatureGlyph name={name} surface="map" owner={{ color: "red", faction: "sol" }} />
      </svg>,
    );
    const pieces = [...container.querySelectorAll("[data-unit]:not([data-ghost])")];
    expect(pieces.map((el) => el.getAttribute("data-unit"))).toEqual(units);
    for (const unit of units) expect(getAllByRole("img", { name: `sol ${unit}` }).length).toBeGreaterThan(0);
    const sprite = pieces[0].querySelector<HTMLElement>('[role="img"]')!;
    expect(sprite.style.backgroundImage).toContain("red");
  });

  it("draws the units the note placed, and none when it placed nothing", () => {
    const unitsOf = (name: Parameters<typeof SignatureGlyph>[0]["name"], units?: string[]) =>
      [
        ...render(
          <svg>
            <SignatureGlyph
              name={name}
              surface="map"
              owner={{ color: "red", faction: "sol", units }}
            />
          </svg>,
        ).container.querySelectorAll("[data-unit]:not([data-ghost])"),
      ].map((el) => el.getAttribute("data-unit"));
    // Star Forge's two options, then nothing placed (an empty list, not a guess).
    expect(unitsOf("starforge", ["dd"])).toEqual(["dd"]);
    expect(unitsOf("starforge", ["ff", "ff"])).toEqual(["ff", "ff"]);
    expect(unitsOf("starforge", [])).toEqual([]);
    expect(unitsOf("orbitaldrop", [])).toEqual([]);
    expect(unitsOf("mitosis", ["mf"])).toEqual(["mf"]);
    expect(unitsOf("liberate", [])).toEqual([]);
    expect(unitsOf("sleeper", ["mf", "gf"])).toEqual(["mf", "gf"]);
    expect(unitsOf("reclamation", ["sd"])).toEqual(["sd"]);
    expect(unitsOf("foresight", ["dd"])).toEqual(["dd"]);
    expect(unitsOf("indoctrinate", ["mf"])).toEqual(["mf"]);
    // An old entry without the field keeps the present choice.
    expect(unitsOf("liberate")).toEqual(["gf"]);
    expect(unitsOf("sleeper")).toEqual(["pd"]);
  });

  it("Indoctrination turns the rival's infantry into the Yin unit through the egg", () => {
    const draw = (units?: string[]) =>
      render(
        <svg>
          <SignatureGlyph
            name="indoctrinate"
            surface="map"
            owner={{ color: "blue", faction: "yin", units }}
            rival={{ color: "red", faction: "sol" }}
          />
        </svg>,
      ).container;
    const part = (root: HTMLElement, name: string) => root.querySelector<HTMLElement>(`[data-part="${name}"]`)!;
    const sprite = (root: HTMLElement, name: string) =>
      part(root, name).querySelector<HTMLElement>('[role="img"]')!.style.backgroundImage;
    const beat = (el: Element) => Number((el as HTMLElement).style.getPropertyValue("--at"));

    const root = draw(["mf"]);
    expect(part(root, "rival").querySelector("[data-unit]")!.getAttribute("data-unit")).toBe("gf");
    expect(part(root, "brother").querySelector("[data-unit]")!.getAttribute("data-unit")).toBe("mf");
    expect(sprite(root, "rival")).toContain("red");
    expect(sprite(root, "brother")).toContain("blu");
    // The rival is gone before the Yin unit appears; the closed egg stands between the two.
    expect(part(root, "egg")).not.toBeNull();
    expect(beat(part(root, "rival"))).toBeLessThan(beat(part(root, "brother")));
    // Quiet (T-0063): no white flash, the golden core is the only warm spot.
    expect(root.querySelector('[class*="flash"], [class*="fillHot"], [class*="strokeHot"]')).toBeNull();
    expect(root.querySelectorAll('[class*="yinCore"]')).toHaveLength(1);
    // An old entry without the field: the infantry of the card.
    expect(part(draw(), "brother").querySelector("[data-unit]")!.getAttribute("data-unit")).toBe("gf");
  });

  it.each([
    ["ambush", ["ca", "dd"]],
    ["raid", ["dd", "dd", "dd", "dd", "dd"]],
    ["eidolon", ["mf", "mf"]],
  ] as const)("%s shows real units in the battle window", (name, units) => {
    const { container } = render(
      <svg>
        <SignatureGlyph name={name} owner={{ color: "red", faction: "sol" }} />
      </svg>,
    );
    const pieces = [...container.querySelectorAll<HTMLElement>("[data-unit]:not([data-ghost])")];
    expect(pieces.map((el) => el.getAttribute("data-unit"))).toEqual(units);
    for (const piece of pieces) {
      expect(piece.querySelector<HTMLElement>('[role="img"]')!.style.backgroundImage).toContain("red");
      // Ships stand at the fixed angle of the fleet; a mech stands upright (RULES.md 64.5).
      const turned = (piece.firstElementChild as HTMLElement).style.transform;
      expect(turned).toBe(piece.getAttribute("data-unit") === "mf" ? "" : "rotate(135deg)");
    }
  });

  it.each([
    ["exotrireme", ["ca", "dd"]],
    ["singularity", ["dd"]],
    ["devourmaw", ["dd"]],
  ] as const)("%s draws the ships the note destroyed in the victim's colour", (name, lost) => {
    const draw = (rival?: { color: string; faction: string; units?: string[] }) =>
      render(
        <svg>
          <SignatureGlyph name={name} rival={rival} />
        </svg>,
      ).container;
    const pieces = (root: HTMLElement) => [...root.querySelectorAll<HTMLElement>("[data-unit]")];
    const victim = { color: "blue", faction: "sol", units: [...lost] };
    const real = draw(victim);
    expect(pieces(real).map((el) => el.getAttribute("data-unit"))).toEqual(lost);
    for (const piece of pieces(real)) {
      expect(piece.querySelector<HTMLElement>('[role="img"]')!.style.backgroundImage).toContain("blu");
      // Where the silhouette stood, at the same beats.
      expect(piece.parentElement!.getAttribute("style")).toContain("--at");
    }
    // An old entry without the field keeps the plain silhouette (no sprite at all).
    expect(pieces(draw())).toEqual([]);
  });

  it.each(["exotrireme", "singularity", "devourmaw"] as const)(
    "%s: the enemy ships face the owner on both sides, ground units stand upright",
    (name) => {
      const angle = (unit: string, mirror: boolean) => {
        const { container } = render(
          <svg>
            <SignatureGlyph name={name} mirror={mirror} rival={{ color: "blue", faction: "sol", units: [unit] }} />
          </svg>,
        );
        const turned = container.querySelector<HTMLElement>("[data-unit]")!.firstElementChild as HTMLElement;
        const flipped = container.querySelector("[data-sig]")!.getAttribute("transform")!.startsWith("scale(-");
        expect(flipped).toBe(mirror);
        return turned.style.transform;
      };
      // Ship artwork points up-left (225 deg): -45 turns the bow to the left, where the owner's fleet
      // is; the mirrored glyph turns it to the right. The same angles as the fleets of the window.
      for (const mirror of [false, true]) {
        expect(angle("dd", mirror)).toBe("rotate(-45deg)");
        expect(angle("ff", mirror)).toBe("rotate(-90deg)");
        for (const upright of ["gf", "mf", "pd", "ws"]) expect(angle(upright, mirror)).toBe("");
      }
    },
  );

  it("no mark stays on the unit count: the seal and the rocks go, the plot lies beside it", () => {
    const part = (name: "toll" | "plot" | "deorbit", selector: string) => [
      ...render(
        <svg>
          <SignatureGlyph name={name} surface="map" />
        </svg>,
      ).container.querySelectorAll<SVGElement>(`[data-part="${selector}"]`),
    ];
    const leaves = (el: SVGElement) => {
      expect(el.getAttribute("class")).toMatch(/fadeOut/);
      const end = Number(el.style.getPropertyValue("--at")) + Number(el.style.getPropertyValue("--len"));
      expect(end).toBeLessThanOrEqual(6); // half of the 12 beats
    };
    expect(part("toll", "seal")).toHaveLength(1);
    part("toll", "seal").forEach(leaves);
    expect(part("deorbit", "rock")).toHaveLength(4);
    part("deorbit", "rock").forEach(leaves);
    expect(part("plot", "plot")[0].getAttribute("transform")).toBe("translate(52 -20)");
  });

  it("is enlarged only on the map", () => {
    const transformOf = (surface: "map" | "battle") =>
      render(
        <svg>
          <SignatureGlyph name="ambush" surface={surface} />
        </svg>,
      )
        .container.querySelector("[data-sig]")!
        .getAttribute("transform");
    expect(transformOf("map")).toBe(`scale(${MAP_GLYPH_SCALE})`);
    expect(transformOf("battle")).toBeNull();
  });

  it("covers every signature recipe, map and battle alike", () => {
    for (const [component, fx] of Object.entries(SIGNATURE_FX)) {
      expect(SIGNATURE_GLYPHS, component).toContain(fx.recipe.mark);
      if (!isBattleRecipe(fx.recipe)) expect(fx.recipe.target, component).toBe("token");
    }
  });
});
