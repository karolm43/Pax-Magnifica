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
  to: null,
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

  it("Ahk Ravin's swap keeps its feed line but plays no board moment (T-0131)", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "crimson_swap", player_id: "p2", value: "101", detail: "103",
               units: { cruiser: 1, destroyer: 1 } }),
      ]),
      isHero,
    );
    expect(moments).toEqual([]);
  });

  it("Sundered keeps its feed line but plays no board moment (T-0131)", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "sundered", player_id: "p2", position: "tr", delta: 3,
               units: { infantry: 2, destroyer: 1 } }),
      ]),
      isHero,
    );
    expect(moments).toEqual([]);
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
