import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact } from "@/api/useBoardEditor";
import type { Tile } from "@/entities/game/types";
import { HERO_BOARD_FX, fxTargets } from "./heroBoardFx";
import { momentsForEntry, type HeroArea } from "./keyMoments";

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

function entry(facts: ActivityFact[]): ActivityEntry {
  return {
    seq: 12,
    is_current: true,
    created_at: null,
    activity: {
      kind: "tactical",
      action: "component.use",
      actor_id: "p1",
      target_id: null,
      subject: null,
      detail: null,
      round: 4,
      phase: "action",
      facts,
    },
  };
}

function tile(position: string, systemId = "19"): Tile {
  return {
    position,
    systemId,
    unitsByFaction: {},
    planets: {},
    properties: { x: 0, y: 0 },
  } as unknown as Tile;
}

const HEROES: [string, HeroArea["kind"], string][] = [
  ["keleresherokuuasi", "keleres_overwing", "overwing"],
  ["keleresheroharka", "keleres_covenant", "covenant"],
  ["keleresheroodlynn", "keleres_archon", "archon"],
];

describe("Keleres board effects (RULES.md 62.25)", () => {
  it.each(HEROES)("%s: the moment carries its area and the effect hits that system", (id, kind, mark) => {
    const [hero] = momentsForEntry(
      entry([
        fact({ type: "leader", player_id: "p1", value: id, detail: "purged" }),
        fact({ type: "area", player_id: "p1", value: "105", detail: kind }),
      ]),
      (leader) => leader === id,
    );
    expect(hero.kind === "hero" && hero.leaderId).toBe(id);
    const areas = hero.kind === "hero" ? hero.areas : undefined;
    expect(areas).toEqual([{ position: "105", self: true, kind }]);
    const recipe = HERO_BOARD_FX[id];
    expect(recipe.mark).toBe(mark);
    const owner = { faction: "keleresa", color: null, areas };
    expect(fxTargets(recipe, [tile("101"), tile("105")], owner, null)).toEqual(["105"]);
  });

  it("each Tribunii hero has its own mark, flash and sounds inside the effect", () => {
    const recipes = HEROES.map(([id]) => HERO_BOARD_FX[id]);
    expect(new Set(recipes.map((r) => r.mark)).size).toBe(3);
    for (const recipe of recipes) {
      expect(recipe.flashAt).toBeGreaterThan(0);
      expect(recipe.flashAt).toBeLessThan(recipe.ms);
      expect(recipe.sounds?.length).toBeGreaterThanOrEqual(5);
      expect(recipe.sounds?.every((s) => s.at < recipe.ms)).toBe(true);
    }
  });
});
