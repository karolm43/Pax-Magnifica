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
  FACETS,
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
  it("Sharsiss: a serpent with a head winds round the planet, a sword pins the plot card", () => {
    const { container } = render(
      <svg>
        <CoilMark tile={tile("105", 100)} index={0} />
        <CoilMark tile={tile("106", 500)} index={1} />
      </svg>,
    );
    // The head travels the very line the body is revealed along.
    const reveal = container.querySelector("mask path")!;
    expect(reveal.getAttribute("d")).toBe(COIL_PATH);
    expect(container.querySelectorAll("[data-head]")).toHaveLength(2);
    expect(container.querySelectorAll("[data-dagger]")).toHaveLength(2);
    expect(container.querySelectorAll("[data-card]")).toHaveLength(2);
    // Two homes at once: each body uses its own mask.
    const ids = [...container.querySelectorAll("mask")].map((m) => m.id);
    expect(new Set(ids).size).toBe(2);
    // The planet in the middle stays free of the body.
    const radii = COIL_PATH.slice(2).split(" L ").map((p) => Math.hypot(...(p.split(" ").map(Number) as [number, number])));
    expect(Math.min(...radii)).toBeGreaterThan(80);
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
    expect(FACETS).toHaveLength(18);
    expect(eternity.container.querySelectorAll("[data-facet]")).toHaveLength(FACETS.length);
  });

  it("Sharsiss Hollow ignites the planets its owner controls, not a rival's", () => {
    const shared = {
      ...tile("101", 100),
      systemId: "37",
      planets: { arinam: { controlledBy: "obsidian" }, meer: { controlledBy: "sol" } },
    } as unknown as Tile;
    const { container } = render(
      <svg>
        <EternityMark tile={shared} index={0} owner={{ faction: "obsidian", color: "blue" }} />
      </svg>,
    );
    const lit = [...container.querySelectorAll("[data-planet]")].map((el) => el.getAttribute("data-planet"));
    expect(lit).toEqual(["arinam"]);
  });

  it("layouts are fixed (no randomness)", () => {
    expect(CRACKS.map((c) => c.lag)).toEqual(CRACKS.map((_, i) => 400 + ((i * 173) % 1400)));
  });
});
