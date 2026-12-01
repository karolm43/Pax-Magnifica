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
  it.each(["starforge", "orbitaldrop", "assimilate", "sleeper", "edict", "indoctrinate",
    "foresight", "mitosis", "reclamation", "deorbit", "biomes", "peace", "toll", "plot", "parasite",
    "watcher", "liberate", "visionaria", "resplice", "nanoforge", "mageon"] as const)(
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
    },
  );
});
