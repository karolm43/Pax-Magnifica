import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import { Mark } from "./HeroFxMarks";

const tile = (position: string): Tile =>
  ({
    position,
    systemId: "19",
    unitsByFaction: {},
    planets: {},
    properties: { x: 100, y: 200 },
  }) as unknown as Tile;

/**
 * Signature marks (RULES.md 64.5) are drawn by the generic `Mark` in their own system. The
 * recipes live in `signatureFx.ts`; this test only proves each mark exists and paints.
 */
describe("faction signature marks", () => {
  it("Starlancer shows only the named activator's token", () => {
    const props = { tile: tile("105"), index: 0, owner: { faction: "mahact", color: "red" } };
    const { container, rerender } = render(
      <svg><Mark mark="starlancer" {...props} victim={{ faction: "sol", color: "blue" }} /></svg>,
    );
    expect(container.querySelector("image")?.getAttribute("href")).toContain("command_blu.webp");
    rerender(<svg><Mark mark="starlancer" {...props} /></svg>);
    expect(container.querySelector('[data-sig="starlancer"]')).toBeInTheDocument();
    expect(container.querySelectorAll("image").length).toBe(0);
  });

  it.each(["starforge", "orbitaldrop", "assimilate", "sleeper", "edict", "indoctrinate",
    "foresight", "mitosis", "reclamation", "deorbit", "biomes", "peace", "toll", "plot",
    "watcher", "liberate", "mageon"] as const)(
    "%s draws inside its system",
    (mark) => {
      const { container } = render(
        <svg>
          <Mark mark={mark} tile={tile("105")} index={0} />
        </svg>,
      );
      const group = container.querySelector(`[data-mark="${mark}"]`);
      expect(group).not.toBeNull();
      const shapes = group!.querySelectorAll("path, circle, rect, line, ellipse");
      expect(shapes.length).toBeGreaterThan(2);
      // Only the outline of the hex, no filled wash over the units.
      expect(group!.querySelector('[class*="hexRim"]')).not.toBeNull();
    },
  );

  it("a hero mark gets the same outline, never a filled hex", () => {
    const { container } = render(
      <svg>
        <Mark mark="carapace" tile={tile("105")} index={0} />
      </svg>,
    );
    expect(container.querySelectorAll('[class*="hexRim"]')).toHaveLength(1);
  });

  const unitsOf = (mark: "starforge" | "foresight", units?: Record<string, number>) => {
    const { container } = render(
      <svg>
        <Mark
          mark={mark}
          tile={tile("105")}
          index={0}
          units={units}
          owner={{ faction: "muaat", color: "red" }}
        />
      </svg>,
    );
    return [...container.querySelectorAll("[data-unit]:not([data-ghost])")].map((el) => el.getAttribute("data-unit"));
  };

  it("Star Forge draws the units the note placed, never a guess from the system", () => {
    expect(unitsOf("starforge", { destroyer: 1 })).toEqual(["dd"]);
    expect(unitsOf("starforge", { fighter: 2 })).toEqual(["ff", "ff"]);
    expect(unitsOf("starforge", {})).toEqual([]);
    // An old entry without the field keeps the default specimen (the card's first option).
    expect(unitsOf("starforge")).toEqual(["ff", "ff"]);
  });

  it("Foresight draws the ships the note moved; without the field a cruiser", () => {
    expect(unitsOf("foresight", { cruiser: 1, destroyer: 2 })).toEqual(["ca", "dd", "dd"]);
    expect(unitsOf("foresight")).toEqual(["ca"]);
  });
});
