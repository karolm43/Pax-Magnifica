import { render } from "@testing-library/react";
import { createElement } from "react";
import { describe, expect, it } from "vitest";
import { getPlanetData } from "@/entities/lookup/planets";
import {
  getPlanetTileArt,
  globeOutline,
  globeRadiusOf,
  type PlanetArt,
} from "@/entities/lookup/planetTileArt";
import type { Point } from "@/entities/data/types";
import planetShapes from "@/entities/data/planetOutlines.json";
import { PlanetStage, shellPath, StrikeLayer } from "./InvasionFx";

/** Bottom of the globe on the stage (`GLOBE_FLOOR` in InvasionFx). */
const FLOOR = 332;

function shapeOf(id: string) {
  const art = getPlanetTileArt(getPlanetData(id)!)!;
  const globeR = globeRadiusOf(art);
  return { art, globeR, outline: globeOutline(art, globeR)! };
}

/** Even-odd test: is a point inside the polygon. */
function inside(x: number, y: number, outline: Point[]): boolean {
  return outline.reduce((odd, p, n) => {
    const q = outline[(n + 1) % outline.length];
    const crosses =
      p.y > y !== q.y > y && x < ((q.x - p.x) * (y - p.y)) / (q.y - p.y) + p.x;
    return crosses ? !odd : odd;
  }, false);
}

const SHAPED = Object.keys(planetShapes.outlines);
/** Every pixel ships, guns and pods can stand at, and some beyond. */
const ROW = Array.from({ length: 321 }, (_, n) => n - 160);
const ROLLS = Array.from({ length: 40 }, () => 9);

const cssPx = (el: HTMLElement, name: string) => parseFloat(el.style.getPropertyValue(name));

describe("shellPath (T-0919)", () => {
  it("keeps the path to a round planet", () => {
    const { ax, iy } = shellPath(40, 76);
    expect(ax).toBe(40);
    expect(iy).toBeCloseTo(FLOOR - 76 - Math.sqrt(76 ** 2 - 40 ** 2) + 6, 6);
    expect(shellPath(200, 76).ax).toBe(58);
  });

  it.each(SHAPED)("hits %s itself from every place, and a miss ends above it", (id) => {
    const { globeR, outline } = shapeOf(id);
    const outside = ROW.filter((x) => {
      const { ax, iy } = shellPath(x, globeR, 0, outline);
      const y = iy - (FLOOR - 2 * globeR);
      // Not only the point: the blast needs some surface beside and below it.
      return !(
        [-3, 0, 3].every((d) => inside(globeR + ax + d, y, outline)) &&
        inside(globeR + ax, y + 5, outline)
      );
    });
    expect(outside).toEqual([]);
    for (const x of ROW) {
      const hit = shellPath(x, globeR, 0, outline);
      expect(shellPath(x, globeR, 14, outline).iy).toBeCloseTo(hit.iy - 20, 6);
    }
  });

  it("passes a thin arm and hits the body behind it", () => {
    // An arm 9 px thick on the left (x 10..60) of a block (x 60..100).
    const outline = [[10, 40], [100, 40], [100, 120], [60, 120], [60, 49], [10, 49]].map(
      ([x, y]) => ({ x, y }),
    );
    const { ax, iy } = shellPath(-45, 76, 0, outline);
    expect(76 + ax).toBeGreaterThanOrEqual(60);
    expect(inside(76 + ax + 1, iy - (FLOOR - 152), outline)).toBe(true);
  });
});

describe("Space Cannon Defense on a shaped planet (T-0919)", () => {
  it.each(SHAPED)("fires from the surface of %s", (id) => {
    const { art, globeR, outline } = shapeOf(id);
    const layer = (entryId: number) =>
      createElement(StrikeLayer, {
        entry: {
          passed: false,
          rolls: [{ baseType: "pds", count: 1, hitsOn: 5, dice: ROLLS }],
        } as never,
        entryId,
        startMs: 0,
        from: "ground",
        shipCount: 1,
        globeR,
        art,
      });
    const { container, rerender } = render(layer(0));
    rerender(layer(1));
    const shots = [...container.querySelectorAll<HTMLElement>("i")].filter((el) =>
      el.style.getPropertyValue("--sx"),
    );
    expect(shots).toHaveLength(ROLLS.length);
    for (const shot of shots) {
      // One pod straight above the middle: `--sx` is the place of the gun itself.
      const y = cssPx(shot, "--sy") - (FLOOR - 2 * globeR);
      expect(inside(globeR + cssPx(shot, "--sx"), y, outline)).toBe(true);
    }
  });
});

describe("landing pods (T-0919)", () => {
  const pods = (id: string, art: PlanetArt, globeR: number, count: number) => {
    const { container } = render(
      createElement(PlanetStage, {
        surface: "neutral",
        art,
        globeR,
        shielded: false,
        collapsed: false,
        strike: null,
        ships: Array.from({ length: count }, () => ({ node: id, state: "hold" as const })),
      }),
    );
    return [...container.querySelectorAll<HTMLElement>('[data-state="hold"]')];
  };

  it.each(SHAPED)("lands every pod on the surface of %s below it", (id) => {
    const { art, globeR, outline } = shapeOf(id);
    for (const count of [1, 2, 3, 5, 8]) {
      for (const pod of pods(id, art, globeR, count)) {
        const x = globeR + cssPx(pod, "--dx");
        const y = cssPx(pod, "--land-y") - 11 - (FLOOR - 2 * globeR);
        const standsAt = (px: number) =>
          inside(px, y + 6, outline) && !inside(px, y - 0.5, outline);
        // 13 px of the shape on top of each other in the pod's own column.
        const column = Array.from({ length: 2 * globeR }, (_, n) => inside(x, n, outline));
        const hasSurface = column.some((_, n) =>
          Array.from({ length: 13 }, (__, k) => column[n + k]).every(Boolean),
        );
        if (hasSurface) expect(standsAt(x), `pod at ${x}`).toBe(true);
        // Beside the shape: the height of a surface that exists.
        else expect(ROW.some((d) => standsAt(x + d)), `pod at ${x}`).toBe(true);
      }
    }
  });

  it("gives pods different heights on New Terra, also beside the rock", () => {
    const { art, globeR, outline } = shapeOf("neutera");
    const row = pods("neutera", art, globeR, 4);
    const dx = row.map((pod) => cssPx(pod, "--dx"));
    const land = row.map((pod) => cssPx(pod, "--land-y"));
    expect(new Set(land).size).toBeGreaterThan(1);
    const [first] = dx;
    // The outer pods hang beside the rock: nothing of it lies under them.
    expect(outline.every((p) => p.x > globeR + first)).toBe(true);
    // The rock is high on the right and low on the left.
    expect(land[0]).toBeGreaterThan(land[3]);
  });

  it("leaves the pods of a round planet to the common height", () => {
    const art = getPlanetTileArt(getPlanetData("arretze")!)!;
    const [pod] = pods("arretze", art, 76, 1);
    expect(pod.style.getPropertyValue("--land-y")).toBe("");
    expect(cssPx(pod.closest<HTMLElement>('[style*="--globe-r"]')!, "--land-y")).toBe(191);
  });
});
