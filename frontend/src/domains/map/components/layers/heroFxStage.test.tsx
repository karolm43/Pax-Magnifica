import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Tile } from "@/entities/game/types";
import { TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import { getPlanetPositionsBySystemId } from "@/entities/lookup/planets";
import { MAP_GLYPH_SCALE } from "@/shared/ui/SignatureMarks/SignatureMarks";
import { getRenderedStackFootprint } from "@/entities/geometry/renderedStackGeometry";
import { parsePlanetsFromCoords } from "@/entities/positioning/coordinateUtils";
import {
  centeredFootprint,
  createBounds,
  createReservedBounds,
  intersectionArea,
} from "@/entities/positioning/groundLayoutGeometry";
import type { EntityStack } from "@/entities/positioning/types";
import { MAX_MARKS_PER_SYSTEM, TileMarks, flashPoint, heroPods, markPoint, tilePlanets } from "./HeroFxMarks";
import { POD, podSpots } from "./yinPodSpot";

/** Tile 37 (Arinam + Meer) at (100, 200); the planet positions are the printed board ones. */
function tile(planets: Record<string, unknown> = { arinam: {}, meer: {} }): Tile {
  return {
    position: "105",
    systemId: "37",
    planets,
    unitsByFaction: {},
    properties: { x: 100, y: 200 },
  } as unknown as Tile;
}

const systemCentre = { x: 100 + TILE_WIDTH / 2, y: 200 + TILE_HEIGHT / 2 };
const arinam = (() => {
  const local = getPlanetPositionsBySystemId("37")["arinam"];
  return { x: 100 + local.x, y: 200 + local.y };
})();

describe("signature stage (RULES.md 64.5)", () => {
  it("follows Meer on a two-planet tile and Avernus at its actual token placement", () => {
    const world = tile();
    expect(markPoint(world, "meer")).not.toEqual(arinam);
    expect(markPoint(world, "meer")).not.toEqual(systemCentre);
    const token = { entityType: "token", entityId: "avernus", x: 87, y: 121 };
    expect(markPoint({ ...world, entityPlacements: { token } } as unknown as Tile, "avernus"))
      .toEqual({ x: 197, y: 311 });
  });
  it("a named planet puts the mark on the planet, not in the middle of the hex", () => {
    expect(markPoint(tile(), "arinam")).toEqual(arinam);
    expect(markPoint(tile())).toEqual(systemCentre);
    expect(markPoint(tile(), "ariane")).toEqual(systemCentre); // unknown planet: system centre
  });

  it("the flash spreads from the first target: its planet, else the system centre", () => {
    expect(flashPoint(tile(), ["arinam"])).toEqual(arinam);
    expect(flashPoint(tile())).toEqual(systemCentre);
    expect(flashPoint(tile(), ["ariane"])).toEqual(systemCentre); // planet of another system
  });

  it("several planets of one system make one mark each, at most four", () => {
    const planets = ["arinam", "ariane", "meer", "mr", "jord", "lodor"];
    const only = { arinam: {}, meer: {}, mr: {}, jord: {}, lodor: {} };
    expect(tilePlanets(planets, tile(only))).toEqual(["arinam", "meer", "mr", "jord"]);
    expect(MAX_MARKS_PER_SYSTEM).toBe(4);
  });

  it("draws one mark per planet - each translated onto its own planet", () => {
    const { container } = render(
      <svg>
        <TileMarks mark="mitosis" tile={tile()} index={0} planets={["arinam", "meer"]} />
      </svg>,
    );
    const marks = [...container.querySelectorAll('[data-mark="mitosis"]')];
    expect(marks.map((m) => m.getAttribute("data-planet"))).toEqual(["arinam", "meer"]);
    const local = getPlanetPositionsBySystemId("37");
    for (const mark of marks) {
      const planet = mark.getAttribute("data-planet") ?? "";
      expect(mark.querySelector("[data-spot]")!.getAttribute("transform")).toBe(
        `translate(${100 + local[planet].x} ${200 + local[planet].y})`,
      );
    }
  });

  it("each mark draws the units its own note placed, in that planet's mark", () => {
    const { container } = render(
      <svg>
        <TileMarks
          mark="sleeper"
          tile={tile()}
          index={0}
          planets={["arinam", "meer"]}
          owner={{ faction: "arborec", color: "red" }}
          units={[
            { planet: "arinam", units: { pds: 1 } },
            { planet: "meer", units: { mech: 1, infantry: 1 } },
          ]}
        />
      </svg>,
    );
    const unitsOf = (planet: string) =>
      [
        ...container.querySelectorAll(
          `[data-mark="sleeper"][data-planet="${planet}"] [data-unit]`,
        ),
      ].map((el) => el.getAttribute("data-unit"));
    expect(unitsOf("arinam")).toEqual(["pd"]);
    expect(unitsOf("meer")).toEqual(["mf", "gf"]);
  });

  it("several marks of one system share one outline and shrink, so each planet stays visible", () => {
    const scaleOf = (planets: string[]) => {
      const { container } = render(
        <svg>
          <TileMarks mark="mitosis" tile={tile()} index={0} planets={planets} />
        </svg>,
      );
      expect(container.querySelectorAll('[class*="hexRim"]')).toHaveLength(1);
      return Number(/scale\(([\d.]+)\)/.exec(container.querySelector("[data-sig]")!.getAttribute("transform")!)![1]);
    };
    expect(scaleOf(["arinam"])).toBe(MAP_GLYPH_SCALE);
    expect(scaleOf(["arinam", "meer"])).toBeLessThan(MAP_GLYPH_SCALE);
  });

  it("Indoctrination shows the rival's infantry in the colour of the other side of the combat", () => {
    const players = [
      { faction: "yin", color: "blue" },
      { faction: "sol", color: "red" },
    ];
    const rivalSprite = (
      meer: Record<string, unknown>,
      victim?: { faction: string | null; color: string | null } | null,
    ) => {
      const { container } = render(
        <svg>
          <TileMarks
            mark="indoctrinate"
            tile={tile({ meer })}
            index={0}
            planets={["meer"]}
            owner={{ faction: "yin", color: "blue" }}
            players={players}
            victim={victim}
          />
        </svg>,
      );
      return container.querySelector<HTMLElement>('[data-part="rival"] [role="img"]')?.style.backgroundImage;
    };
    const infantry = [{ entityId: "gf", entityType: "unit", count: 1 }];
    // Yin attacks: the controller is the rival, even when its last infantry was replaced.
    expect(rivalSprite({ controlledBy: "sol", unitsByFaction: { yin: infantry } })).toContain("red");
    // Yin defends: the rival is the other player on the planet.
    expect(rivalSprite({ controlledBy: "yin", unitsByFaction: { yin: infantry, sol: infantry } })).toContain("red");
    // Nobody to see: a plain silhouette, never a guessed colour.
    expect(rivalSprite({ controlledBy: "yin", unitsByFaction: { yin: infantry } })).toBeUndefined();
    // The note's victim wins over the guess: blue's soldier is shown, not the controller's red.
    expect(
      rivalSprite(
        { controlledBy: "sol", unitsByFaction: { yin: infantry, sol: infantry } },
        { faction: "yin", color: "blue" },
      ),
    ).toContain("blu");
  });

  it("without a planet the system keeps a single mark at its centre", () => {
    const { container } = render(
      <svg>
        <TileMarks mark="mitosis" tile={tile()} index={0} planets={["ariane"]} />
      </svg>,
    );
    const marks = [...container.querySelectorAll('[data-mark="mitosis"]')];
    expect(marks).toHaveLength(1);
    expect(marks[0].getAttribute("data-planet")).toBeNull();
    expect(marks[0].querySelector("[data-spot]")!.getAttribute("transform")).toBe(
      `translate(${systemCentre.x} ${systemCentre.y})`,
    );
  });
});

describe("L1Z1X hero (RULES.md 64.4)", () => {
  const draw = (units: Record<string, unknown>, heroShips?: Record<string, number>) =>
    render(
      <svg>
        <TileMarks
          mark="warp"
          tile={{ ...tile(), unitsByFaction: units } as unknown as Tile}
          index={0}
          owner={{ faction: "l1z1x", color: "red" }}
          heroShips={heroShips}
        />
      </svg>,
    ).container;
  const ship = (entityId: string, count: number) => ({ entityId, entityType: "unit", count });
  const shown = (root: HTMLElement) => [...root.querySelectorAll("[data-unit]")].map((el) => el.getAttribute("data-unit"));

  it("shows the owner's flagship and dreadnoughts of the system, at most three, no other ship", () => {
    const own = [ship("ca", 2), ship("dn", 4), ship("fs", 1)];
    expect(shown(draw({ l1z1x: own, sol: [ship("dn", 2)] }))).toEqual(["fs", "dn", "dn"]);
    expect(shown(draw({ l1z1x: [ship("dn", 1)] }))).toEqual(["dn"]);
  });

  it("the hero entry's ships win over what stands in the system, at most three", () => {
    // A dreadnought and a flagship already there; the hero moved one flagship and two dreadnoughts.
    const own = [ship("dn", 1), ship("fs", 1)];
    const root = draw({ l1z1x: own }, { flagship: 1, dreadnought: 2 });
    expect(shown(root)).toEqual(["fs", "dn", "dn"]);
    expect(shown(draw({ l1z1x: own }, { dreadnought: 5 }))).toEqual(["dn", "dn", "dn"]);
  });

  it("without such a ship the red eye stays open", () => {
    const root = draw({ l1z1x: [ship("ca", 1)] });
    expect(shown(root)).toEqual([]);
    expect(root.querySelector('[data-part="pupil"]')!.getAttribute("class")).toBeNull();
  });
});

describe("Yin hero (RULES.md 64.4)", () => {
  const owner = { faction: "yin", color: "blue" };
  const infantry = (count: number) => [{ entityId: "gf", entityType: "unit", count }];
  const board = (planets: Record<string, unknown>) => ({ ...tile(planets), entityPlacements: [] }) as Tile;
  const crowded = board({
    arinam: { unitsByFaction: { yin: infantry(5) } },
    meer: { unitsByFaction: { yin: infantry(5) } },
  });
  const draw = (on: Tile, run: { planets?: string[]; heroUnits?: Record<string, number> }) =>
    render(
      <svg>
        <TileMarks mark="drop" tile={on} index={0} owner={owner} pods={heroPods([on], { ...owner, ...run })} />
      </svg>,
    ).container;
  const podsOn = (root: HTMLElement, planet: string) =>
    root.querySelectorAll(`[data-mark="drop"][data-planet="${planet}"] [data-part="pod"]`);

  it.each([1, 2, 3])("%i infantry: so many pods with one real sprite each, and no other figure", (count) => {
    const root = draw(crowded, { planets: ["arinam"], heroUnits: { arinam: count } });
    const pods = [...podsOn(root, "arinam")];
    expect(pods).toHaveLength(count);
    for (const pod of pods) expect(pod.querySelectorAll('[role="img"][aria-label="yin gf"]')).toHaveLength(1);
    expect(root.querySelectorAll("[data-unit]")).toHaveLength(count);
    // The other planet with Yin infantry was not the hero's choice.
    expect(root.querySelectorAll('[data-mark="drop"]')).toHaveLength(1);
  });

  it("two planets share the three infantry and land one after the other", () => {
    const root = draw(crowded, { planets: ["arinam", "meer"], heroUnits: { arinam: 1, meer: 2 } });
    const order = (planet: string) =>
      [...podsOn(root, planet)].map((pod) => (pod as SVGElement).style.getPropertyValue("--i"));
    expect(order("arinam")).toEqual(["0"]);
    expect(order("meer")).toEqual(["1", "2"]);
  });

  it("never more than three pods over the whole board", () => {
    const second = { ...board({ mr: {} }), position: "106", systemId: "18" };
    const pods = heroPods([crowded, second], { ...owner, heroUnits: { arinam: 2, meer: 2, mr: 2 } });
    expect(pods).toEqual({ arinam: [0, 1], meer: [2] });
  });

  it("an old entry without the numbers: one pod for each planet with Yin infantry", () => {
    const run = { ...owner };
    expect(heroPods([crowded], run)).toEqual({ arinam: [0], meer: [1] });
    expect(heroPods([crowded], { ...run, planets: ["meer"] })).toEqual({ meer: [0] });
    // Nobody left on the board: only the outline of the system, no pod.
    const root = draw(board({ arinam: {}, meer: { unitsByFaction: { sol: infantry(2) } } }), {});
    expect(root.querySelectorAll('[class*="hexRim"]')).toHaveLength(1);
    expect(root.querySelector('[data-part="pod"]')).toBeNull();
  });

  it("the pods leave the names, the values and the unit counts free", () => {
    const [arinamAt, meerAt] = ["arinam", "meer"].map((p) => getPlanetPositionsBySystemId("37")[p]);
    const count = { ...infantry(2)[0], faction: "yin", planetName: "arinam", x: arinamAt.x, y: arinamAt.y };
    const on = { ...crowded, entityPlacements: [count] } as Tile;
    const reserved = [
      ...parsePlanetsFromCoords("37").flatMap(createReservedBounds),
      createBounds(count as EntityStack, getRenderedStackFootprint(count as EntityStack)),
    ];
    for (const n of [1, 2, 3]) {
      const places = podSpots(on, "arinam", n).map(({ x, y }) => ({ x: arinamAt.x + x, y: arinamAt.y + y }));
      const boxes = places.map((at) => createBounds(at, centeredFootprint(POD.width, POD.height)));
      expect(boxes).toHaveLength(n);
      boxes.forEach((box, i) => {
        // Neither on a label or a count nor on another pod.
        const others = [...reserved, ...boxes.filter((_, k) => k !== i)];
        expect(others.filter((other) => intersectionArea(box, other) > 0)).toEqual([]);
        // Still beside its own planet, not the other one.
        const to = (p: { x: number; y: number }) => Math.hypot(places[i].x - p.x, places[i].y - p.y);
        expect(to(arinamAt)).toBeLessThan(to(meerAt));
      });
    }
  });
});
