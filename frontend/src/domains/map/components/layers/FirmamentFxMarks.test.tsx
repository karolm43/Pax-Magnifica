import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import {
  BLISTERS,
  COIL_PATH,
  CRACKS,
  CoilMark,
  EternityMark,
  OrchestraMark,
  SHARDS,
  SeetheMark,
} from "./FirmamentFxMarks";

const tile = (position: string, x: number): Tile =>
  ({
    position,
    systemId: "19",
    unitsByFaction: {},
    planets: {},
    properties: { x, y: 200 },
  }) as unknown as Tile;

describe("Firmament / Obsidian board marks (RULES.md 62.30)", () => {
  it("Sharsiss: a three-turn serpent, a dagger and a plot seal", () => {
    const { container } = render(
      <svg>
        <CoilMark tile={tile("105", 100)} index={0} />
      </svg>,
    );
    expect(COIL_PATH.split(" L ")).toHaveLength(73);
    expect(container.querySelectorAll("[data-coil] path").length).toBeGreaterThanOrEqual(3);
    expect(container.querySelector("[data-dagger]")).not.toBeNull();
  });

  it("The Blade's Orchestra: glass cracks over the home and one string per puppet", () => {
    const { container } = render(
      <svg>
        <OrchestraMark home={tile("104", 0)} puppets={[tile("105", 300), tile("106", 600)]} />
      </svg>,
    );
    expect(container.querySelectorAll("[data-orchestra] line[pathLength]")).toHaveLength(CRACKS.length);
    expect(container.querySelectorAll("[data-string]")).toHaveLength(2);
    const none = render(
      <svg>
        <OrchestraMark home={tile("104", 0)} puppets={[]} />
      </svg>,
    );
    expect(none.container.querySelectorAll("[data-string]")).toHaveLength(0);
  });

  it("Seethe boils a planet; Sharsiss Hollow cracks an obsidian shell", () => {
    const seethe = render(
      <svg>
        <SeetheMark tile={tile("101", 100)} />
      </svg>,
    );
    expect(seethe.container.querySelectorAll("circle")).toHaveLength(BLISTERS.length + 3);
    const eternity = render(
      <svg>
        <EternityMark tile={tile("104", 100)} index={1} />
      </svg>,
    );
    expect(eternity.container.querySelectorAll("polygon")).toHaveLength(SHARDS.length + 1);
  });

  it("layouts are fixed (no randomness)", () => {
    expect(CRACKS.map((c) => c.lag)).toEqual(CRACKS.map((_, i) => 400 + ((i * 173) % 1400)));
  });
});
