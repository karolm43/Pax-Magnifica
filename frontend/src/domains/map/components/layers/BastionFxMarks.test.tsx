import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import { ARCS, ApolloMark, EMBERS, GalvanizeMark, IconMark, LANCES, boltPath } from "./BastionFxMarks";

const tile = (position: string, x: number): Tile =>
  ({
    position,
    systemId: "19",
    unitsByFaction: {},
    planets: {},
    properties: { x, y: 200 },
  }) as unknown as Tile;

describe("Last Bastion board marks (RULES.md 62.27)", () => {
  it("Apollo: a lance and a burst per die, the phoenix halo and embers", () => {
    const { container } = render(<svg><ApolloMark tile={tile("102", 100)} /></svg>);
    expect(container.querySelectorAll("line")).toHaveLength(LANCES.length);
    expect(container.querySelectorAll("circle").length).toBeGreaterThan(LANCES.length + EMBERS.length);
    expect(LANCES.every((l, i) => i === 0 || l.lag > LANCES[i - 1].lag)).toBe(true);
  });

  it("Galvanize: arcs converge and the real token sprite is struck in", () => {
    const { container } = render(<svg><GalvanizeMark tile={tile("102", 100)} /></svg>);
    expect(container.querySelectorAll("path")).toHaveLength(ARCS.length);
    const image = container.querySelector("image");
    expect(image?.getAttribute("href")).toMatch(/marker_galvanize\.png$/);
    expect(boltPath(130).startsWith("M 0 -130")).toBe(true);
  });

  it("The Icon: a trail with ship chevrons and a raised standard", () => {
    const { container } = render(
      <svg><IconMark from={tile("101", 0)} to={tile("103", 400)} /></svg>,
    );
    expect(container.querySelectorAll("rect")).toHaveLength(1);
    expect(container.querySelectorAll("line")).toHaveLength(1);
  });
});
