import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact, ActivityKind } from "@/api/useBoardEditor";
import type { Tile } from "@/entities/game/types";
import { CRIMSON_BOARD_FX, HERO_BOARD_FX, fxTargets } from "./heroBoardFx";
import { momentsForEntry } from "./keyMoments";

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

function entry(facts: ActivityFact[], kind: ActivityKind = "combat"): ActivityEntry {
  return {
    seq: 21,
    is_current: true,
    created_at: null,
    activity: {
      kind,
      action: "component.use",
      actor_id: "p1",
      target_id: null,
      subject: null,
      detail: null,
      round: 3,
      phase: "action",
      facts,
    },
  };
}

function tile(position: string): Tile {
  return {
    position,
    systemId: "19",
    unitsByFaction: {},
    planets: {},
    properties: { x: 0, y: 0 },
  } as unknown as Tile;
}

const isHero = (id: string) => id.endsWith("hero");

const crimson = (over: object) => ({
  kind: "crimson",
  seq: 21,
  player: "p1",
  side: null,
  count: 1,
  ...over,
});

describe("Crimson Rebellion board effects (RULES.md 62.28)", () => {
  it("Fragment Reality breaks open over its space combat, with its own mark", () => {
    const [hero] = momentsForEntry(
      entry([
        fact({ type: "leader", player_id: "p1", value: "crimsonhero", detail: "purged" }),
        fact({ type: "area", player_id: "p1", value: "102", detail: "crimson_fragment" }),
        fact({ type: "area", player_id: "p2", value: "101", detail: "loss" }),
      ]),
      isHero,
    );
    const recipe = HERO_BOARD_FX.crimsonhero;
    expect(recipe.mark).toBe("fragment");
    const others = Object.entries(HERO_BOARD_FX).filter(([id]) => id !== "crimsonhero");
    expect(others.some(([, r]) => r.mark === "fragment")).toBe(false);
    const owner = { faction: "crimson", color: null, areas: hero.kind === "hero" ? hero.areas : [] };
    expect(fxTargets(recipe, [tile("101"), tile("102")], owner, null)).toEqual(["102"]);
  });

  it("placing, flipping (by the new side) and removing a breach are different effects", () => {
    const at = { position: "102", delta: 1 };
    const moments = momentsForEntry(
      entry([
        fact({ type: "breach_placed", value: "inactive", ...at, delta: 2 }),
        fact({ type: "breach_flipped", value: "active", ...at }),
        fact({ type: "breach_flipped", value: "inactive", ...at }),
        fact({ type: "breach_removed", value: "active", ...at }),
      ]),
      isHero,
    );
    expect(moments).toEqual([
      crimson({ fx: "breachopen", position: "102", side: "inactive", count: 2 }),
      crimson({ fx: "breachignite", position: "102", side: "active" }),
      crimson({ fx: "breachquiet", position: "102", side: "inactive" }),
      crimson({ fx: "breachseal", position: "102", side: "active" }),
    ]);
  });

  it("the sever token still plays", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "faction_token", player_id: "p2", value: "severed", detail: "space", position: "104" }),
      ]),
      isHero,
    );
    expect(moments).toEqual([crimson({ fx: "sever", position: "104" })]);
  });

  it("Ahk Ravin sends the target's ships in fact order, not a second run for the agent", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "crimson_swap", player_id: "p2", value: "101", detail: "103",
               units: { cruiser: 1, destroyer: 1 } }),
        fact({ type: "ability_used", player_id: "p1", value: "leaders:crimsonagent" }),
      ]),
      isHero,
    );
    expect(moments).toMatchObject([{
      boardMark: "mirrorswap", player: "p2", positions: ["101", "103"],
      units: [{ units: { cruiser: 1, destroyer: 1 } }],
    }]);
  });

  it("Sundered tears up only the intruders, including carried units", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "sundered", player_id: "p2", position: "tr", units: { carrier: 1 } }),
        fact({ type: "sundered", player_id: "p2", position: "tr", units: { infantry: 2 } }),
        fact({ type: "sundered", player_id: "p1", position: "tr", units: { destroyer: 1 } }),
        fact({ type: "sundered", player_id: "p2", position: "tr", units: { infantry: 1, fighter: 2 } }),
        fact({ type: "sundered", player_id: "p2", position: "105", units: { cruiser: 1 } }),
      ]),
      isHero,
    );
    expect(moments).toMatchObject([{
      boardMark: "sundered", victim: "p2", positions: ["tr"], lost: { carrier: 1, infantry: 3, fighter: 2 },
    }, {
      boardMark: "sundered", victim: "p1", positions: ["tr"], lost: { destroyer: 1 },
    }, {
      boardMark: "sundered", victim: "p2", positions: ["105"], lost: { cruiser: 1 },
    }]);
  });

  const grant = (ship: string) => {
    const e = entry([fact({ type: "ability_used", player_id: "p2", value: "technologies:subatomic",
      detail: `produces a ${ship} at the home dock`, position: "tr" })]);
    e.activity.step = "SPACE_COMBAT";
    return e;
  };
  const build = (...ships: string[]) => {
    const e = entry(ships.map(value => fact({ type: "units", player_id: "p2", value, delta: 1 })), "tactical");
    e.activity.action = "tactical.produce";
    e.activity.subject = "101";
    e.activity.step = "SPACE_COMBAT";
    return e;
  };

  it.each([["cruiser", 2], ["fighter", 6]] as const)(
    "queues one Splicer scene for a grouped %s loss of %i", (ship, count) => {
      const order = build(ship);
      order.activity.facts[0].delta = count;
      expect(momentsForEntry(order, isHero, [grant(ship)])).toMatchObject([
        { boardMark: "subatomic", positions: ["tr"], player: "p2", units: [{ units: { [ship]: count } }] },
      ]);
    },
  );

  it("uses separate grants for two orders of the same type in one combat step", () => {
    const grants = [grant("cruiser"), grant("cruiser")];
    const first = build("cruiser");
    const second = build("cruiser");
    const scene = { boardMark: "subatomic", units: [{ units: { cruiser: 1 } }] };
    expect(momentsForEntry(first, isHero, grants)).toMatchObject([scene]);
    expect(momentsForEntry(second, isHero, [...grants, first])).toMatchObject([scene]);
    expect(momentsForEntry(build("cruiser"), isHero, [...grants, first, second])).toEqual([]);
  });

  it("keeps the matched Splicer hull when another type has no grant", () => {
    const order = build("destroyer", "cruiser");
    expect(momentsForEntry(order, isHero, [grant("cruiser")])).toMatchObject([
      { boardMark: "subatomic", units: [{ units: { cruiser: 1 } }] },
    ]);
  });

  it("consumes two Splicer types once, whether ordered together or separately", () => {
    const grants = [grant("cruiser"), grant("destroyer")];
    const expected = ["cruiser", "destroyer"].map(ship => ({
      boardMark: "subatomic", positions: ["tr"], player: "p2", units: [{ units: { [ship]: 1 } }],
    }));
    expect(momentsForEntry(build("cruiser", "destroyer"), isHero, grants)).toMatchObject(expected);
    const first = build("cruiser");
    expect(momentsForEntry(first, isHero, grants)).toMatchObject([expected[0]]);
    expect(momentsForEntry(build("destroyer"), isHero, [...grants, first])).toMatchObject([expected[1]]);
    expect(momentsForEntry(build("cruiser"), isHero, [...grants, first])).toEqual([]);
  });

  it("never treats a skipped grant followed by ordinary or unidentified production as a rebuild", () => {
    const offer = grant("cruiser");
    expect(momentsForEntry(offer, isHero)).toEqual([]);
    const order = build("cruiser");
    expect(momentsForEntry(order, isHero)).toEqual([]);
    order.activity.facts[0].player_id = "p1";
    expect(momentsForEntry(order, isHero, [offer])).toEqual([]);
    order.activity.facts[0].player_id = "p2";
    for (const step of ["PRODUCTION", null]) {
      order.activity.step = step;
      expect(momentsForEntry(order, isHero, [offer])).toEqual([]);
    }
  });

  it("every recipe aims at its own system and its sounds end with it", () => {
    const owner = {
      faction: null,
      color: null,
      areas: [{ position: "102", self: true, kind: "gain" as const }],
    };
    for (const recipe of [...Object.values(CRIMSON_BOARD_FX), HERO_BOARD_FX.crimsonhero]) {
      expect(recipe.sounds?.length).toBeGreaterThan(1);
      expect(recipe.sounds?.every((s) => s.at < recipe.ms)).toBe(true);
    }
    for (const recipe of Object.values(CRIMSON_BOARD_FX)) {
      expect(fxTargets(recipe, [tile("101"), tile("102")], owner, null)).toEqual(["102"]);
    }
  });

  it("God-Mode edits and tiles carried by a swap open nothing", () => {
    const placed = fact({ type: "breach_placed", value: "active", position: "102", delta: 1 });
    expect(momentsForEntry(entry([placed], "godmode"), isHero)).toEqual([]);
    const swap = fact({ type: "tile_replaced", value: "102", detail: "20>22" });
    expect(momentsForEntry(entry([placed, swap]), isHero)).toEqual([]);
  });
});
