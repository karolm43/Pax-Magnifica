import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import {
  DispatchMark,
  GRID,
  LOCK_SHARDS,
  MiniaturizeMark,
  PACKETS,
  SLICES,
  SignalMark,
  SurvivalMark,
} from "./RalNelFxMarks";

const tile = (position: string, x: number): Tile =>
  ({
    position,
    systemId: "19",
    unitsByFaction: {},
    planets: {},
    properties: { x, y: 200 },
  }) as unknown as Tile;

describe("Ral Nel board marks (RULES.md 62.29)", () => {
  it("Signal Intrusion: glitch slices, data packets and the padlock that breaks", () => {
    const { container } = render(
      <svg>
        <SignalMark tile={tile("301", 100)} index={0} />
      </svg>,
    );
    expect(container.querySelectorAll("[data-packet]")).toHaveLength(PACKETS.length);
    expect(container.querySelectorAll("rect").length).toBeGreaterThanOrEqual(
      SLICES.length + PACKETS.length + LOCK_SHARDS.length,
    );
    expect(container.querySelector("[data-lock]")).not.toBeNull();
  });

  it("Survival Instinct: ships answer along a beacon from the adjacent system", () => {
    const { container } = render(
      <svg>
        <SurvivalMark from={tile("103", 0)} to={tile("102", 300)} />
      </svg>,
    );
    const beacon = container.querySelector("[data-survival] > path");
    expect(beacon?.getAttribute("d")).toMatch(/^M /);
    expect(container.querySelectorAll("[data-survival] > g[style]")).toHaveLength(2);
  });

  it("Miniaturization prints a structure from a nano-grid; Last Dispatch fires a lance", () => {
    const mini = render(
      <svg>
        <MiniaturizeMark tile={tile("102", 100)} />
      </svg>,
    );
    expect(mini.container.querySelectorAll("circle")).toHaveLength(GRID.length + 1);
    const shot = render(
      <svg>
        <DispatchMark tile={tile("104", 100)} />
      </svg>,
    );
    expect(shot.container.querySelector("line")).not.toBeNull();
  });

  it("layouts are fixed (no randomness)", () => {
    expect(SLICES.map((s) => s.lag)).toEqual(SLICES.map((_, i) => 300 + ((i * 197) % 1900)));
  });
});
