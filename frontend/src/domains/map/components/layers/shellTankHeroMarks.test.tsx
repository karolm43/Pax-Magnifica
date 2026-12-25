import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import { HERO_BOARD_FX, fxTargets } from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import { CARAPACE_MAX, TANK_CARD, TileMarks, tankLayout } from "./HeroFxMarks";

/** T-0161: the Xxcha hero's shell and the Jol-Nar hero's laboratory tank. */

const tile = (planets: string[] = []): Tile =>
  ({
    position: "105",
    systemId: "26",
    unitsByFaction: {},
    planets: Object.fromEntries(planets.map((p) => [p, { unitsByFaction: {} }])),
    entityPlacements: [],
    properties: { x: 0, y: 0 },
  }) as unknown as Tile;

describe("Xxcha hero - a shell with growth rings (Xxekir Grom)", () => {
  it("shows a proven battery, but not a guessed placement beside an older mech", () => {
    const board = tile(["arinam", "meer"]);
    const pds = { entityId: "pd", entityType: "unit" as const, count: 1 };
    board.planets.arinam.unitsByFaction.xxcha = [pds];
    board.planets.meer.unitsByFaction.xxcha = [pds, { ...pds, entityId: "mf" }];
    const { container } = render(<svg>
      <TileMarks mark="carapace" tile={board} index={0} planets={["arinam", "meer"]}
        owner={{ faction: "xxcha", color: "green" }} heroUnits={{ arinam: 1, meer: 1 }} />
    </svg>);
    expect(container.querySelectorAll("[data-planet=arinam] [data-unit=pd]")).toHaveLength(1);
    expect(container.querySelector("[data-planet=meer] [data-ring]")).not.toBeNull();
    expect(container.querySelector("[data-planet=meer] [data-unit]")).toBeNull();
  });

  const draw = (heroUnits?: Record<string, number>) =>
    render(
      <svg>
        <TileMarks
          mark="carapace"
          tile={tile(["arinam", "meer"])}
          index={0}
          planets={["arinam", "meer"]}
          heroUnits={heroUnits}
        />
      </svg>,
    ).container;

  it("one shell per planet, one growth ring per unit really placed there", () => {
    const shells = [...draw({ arinam: 1, meer: 3 }).querySelectorAll("[data-rings]")];
    expect(shells.map((s) => s.getAttribute("data-rings"))).toEqual(["1", "3"]);
    expect(shells.map((s) => s.querySelectorAll("[data-ring]").length)).toEqual([1, 3]);
    // A tortoise shell from above: a central scute, six costal ones, twelve marginals on the rim;
    // each growth ring runs inside every central and costal scute.
    expect(shells[1].querySelectorAll('[class*="scute"]')).toHaveLength(7);
    expect(shells[1].querySelectorAll('[class*="marginal"]')).toHaveLength(12);
    expect(shells[1].querySelectorAll('[data-ring] [class*="growthLine"]')).toHaveLength(3 * 7);
  });

  it("an old entry (no counts) draws one ring; never more than the card's 4", () => {
    const old = [...draw().querySelectorAll("[data-ring]")];
    expect(old).toHaveLength(2);
    const capped = draw({ arinam: 9, meer: 4 }).querySelectorAll("[data-rings]");
    expect([...capped].map((s) => s.getAttribute("data-rings"))).toEqual([`${CARAPACE_MAX}`, "4"]);
  });

  it("no force dome is left", () => {
    expect(HERO_BOARD_FX["xxchahero-te"].mark).toBe("carapace");
    expect(draw({ arinam: 2 }).querySelector('[class*="dome"]')).toBeNull();
  });
});

describe("Jol-Nar hero - a laboratory tank of swapped technologies (Rin)", () => {
  const draw = (heroTechs?: number) =>
    render(
      <svg>
        <TileMarks mark="labtank" tile={tile()} index={0} heroTechs={heroTechs} />
      </svg>,
    ).container;

  it("one card slot per technology swapped, each an old card sinking and a new one settling", () => {
    const slots = [...draw(5).querySelectorAll("[data-tech]")];
    expect(slots).toHaveLength(5);
    for (const slot of slots) {
      expect(slot.querySelector('[class*="tankOld"]')).not.toBeNull();
      expect(slot.querySelector('[class*="tankNew"]')).not.toBeNull();
    }
    // Nothing swapped (no count): an empty tank, never a stand-in card.
    expect(draw().querySelectorAll("[data-tech]")).toHaveLength(0);
    expect(draw().querySelector('[class*="tankGlass"]')).not.toBeNull();
  });

  it("the cards stand inside the tank without overlapping", () => {
    for (const n of [0, 1, 2, 4, 7, 10]) {
      const { w, h, cards } = tankLayout(n);
      expect(cards).toHaveLength(n);
      for (const c of cards) {
        expect(Math.abs(c.x) + TANK_CARD.w / 2).toBeLessThanOrEqual(w / 2);
        expect(Math.abs(c.y) + TANK_CARD.h / 2).toBeLessThanOrEqual(h / 2);
      }
      for (let i = 0; i < n; i++) {
        for (let j = i + 1; j < n; j++) {
          const apart =
            Math.abs(cards[i].x - cards[j].x) >= TANK_CARD.w || Math.abs(cards[i].y - cards[j].y) >= TANK_CARD.h;
          expect(apart).toBe(true);
        }
      }
    }
  });

  it("one tank, over the Jol-Nar home system only (target home)", () => {
    const at = (position: string, systemId: string, units: boolean): Tile =>
      ({
        position,
        systemId,
        unitsByFaction: units ? { jolnar: [{ entityId: "dd", entityType: "unit", count: 1 }] } : {},
        planets: {},
        properties: { x: 0, y: 0 },
      }) as unknown as Tile;
    const owner = { faction: "jolnar", color: "blue" };
    const recipe = HERO_BOARD_FX.jolnarhero;
    expect(recipe.target).toBe("home");
    const board = [at("101", "19", true), at("102", "12", false), at("103", "26", true)];
    expect(fxTargets(recipe, board, owner, null)).toEqual(["102"]);
    // Home not on the board: one system with Jol-Nar units, never all of them.
    expect(fxTargets(recipe, [board[0], board[2]], owner, null)).toEqual(["101"]);
  });

  it("no printed circuit is left and the board scan is gone", () => {
    expect(HERO_BOARD_FX.jolnarhero.mark).toBe("labtank");
    expect(HERO_BOARD_FX.jolnarhero.sweep).toBeUndefined();
    const root = draw(3);
    expect(root.querySelector('[class*="chip"], [class*="trace"], [class*="node"]')).toBeNull();
  });
});
