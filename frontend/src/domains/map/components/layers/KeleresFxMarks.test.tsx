import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import {
  ARCHON_VOTES,
  ArchonMark,
  COVENANT_CARDS,
  CovenantMark,
  DRAWN,
  OverwingMark,
  SENATE,
  WING,
} from "./KeleresFxMarks";

const tile = {
  position: "105",
  systemId: "19",
  unitsByFaction: {},
  planets: {},
  properties: { x: 100, y: 200 },
} as unknown as Tile;

describe("Keleres board marks (RULES.md 62.25)", () => {
  it("Overwing Zeta: the flagship and two escorts arrive with two shockwaves", () => {
    const { container } = render(<svg><OverwingMark tile={tile} /></svg>);
    expect(WING).toHaveLength(3);
    expect(container.querySelectorAll("[data-ship]")).toHaveLength(WING.length);
    expect(container.querySelectorAll("[data-wave]")).toHaveLength(2);
  });

  it("Erwan's Covenant: exactly three of the revealed cards are drawn", () => {
    const { container } = render(<svg><CovenantMark tile={tile} /></svg>);
    expect(DRAWN.size).toBe(3);
    expect(container.querySelectorAll('[data-card="drawn"]')).toHaveLength(3);
    expect(container.querySelectorAll("[data-card]")).toHaveLength(COVENANT_CARDS);
    // They stay in a fan under the seal, and the seal is the Council's emblem.
    expect(container.querySelectorAll("[data-kept]")).toHaveLength(DRAWN.size);
    expect(container.querySelector("[data-seal] [data-emblem]")!.getAttribute("href")).toContain("factions/keleres");
  });

  it("Operation Archon: six vote pillars in the senate ring and the council gavel", () => {
    const { container } = render(<svg><ArchonMark tile={tile} /></svg>);
    expect(ARCHON_VOTES).toBe(6);
    expect(container.querySelectorAll('[data-pillar="vote"]')).toHaveLength(ARCHON_VOTES);
    expect(container.querySelectorAll("[data-pillar]")).toHaveLength(SENATE);
    expect(container.querySelector("[data-gavel]")).not.toBeNull();
  });
});
