import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import { ApolloMark, EMBERS, LANCES } from "./BastionFxMarks";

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

});
