import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact } from "@/api/useBoardEditor";
import type { Tile } from "@/entities/game/types";
import { DIVE_BOARD_FX, HERO_BOARD_FX, TIDE_BOARD_FX, fxTargets } from "./heroBoardFx";
import { momentsForEntry } from "./keyMoments";

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

function entry(facts: ActivityFact[], kind = "tactical"): ActivityEntry {
  return {
    seq: 11,
    is_current: true,
    created_at: null,
    activity: {
      kind,
      action: "component.use",
      actor_id: "p1",
      target_id: null,
      subject: null,
      detail: null,
      round: 4,
      phase: "action",
      facts,
    },
  } as ActivityEntry;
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

describe("Deepwrought board effects (RULES.md 62.26)", () => {
  it("Wave Function Collapse targets the homes that lose the technology", () => {
    const [hero] = momentsForEntry(
      entry([
        fact({ type: "leader", player_id: "p1", value: "deepwroughthero", detail: "purged" }),
        fact({ type: "area", player_id: "p1", value: "101", detail: "deepwroughtwave" }),
        fact({ type: "area", player_id: "p1", value: "104", detail: "deepwroughtwave" }),
      ]),
      isHero,
    );
    expect(hero.kind === "hero" && hero.areas?.map((a) => a.position)).toEqual(["101", "104"]);
    const recipe = HERO_BOARD_FX.deepwroughthero;
    expect(recipe.mark).toBe("wavefunction");
    expect(recipe.flashAt).toBeLessThan(recipe.ms);
    expect(recipe.sounds?.every((s) => s.at < recipe.ms)).toBe(true);
    const tiles = [tile("101"), tile("104"), tile("105")];
    const owner = {
      faction: "deepwrought",
      color: null,
      areas: hero.kind === "hero" ? hero.areas : [],
    };
    expect(fxTargets(recipe, tiles, owner, null)).toEqual(["101", "104"]);
  });

  it("coexistence raises a tide that names the ocean card gained with it", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "coexisting", player_id: "p1", value: "wellon", position: "102" }),
        fact({ type: "ocean_card", player_id: "p1", value: "ocean1", detail: "gained" }),
      ]),
      isHero,
    );
    expect(moments).toEqual([
      { kind: "tide", seq: 11, player: "p1", position: "102", planet: "wellon", card: "ocean1" },
    ]);
    expect(TIDE_BOARD_FX.mark).toBe("tide");
  });

  it("the Eanautic's dive joins the system it leaves and its home", () => {
    const moments = momentsForEntry(
      entry([fact({ type: "eanautic_dive", player_id: "p1", value: "102", detail: "101" })]),
      isHero,
    );
    expect(moments).toEqual([{ kind: "dive", seq: 11, player: "p1", from: "102", to: "101" }]);
    expect(DIVE_BOARD_FX.mark).toBe("dive");
  });

  it("God-Mode edits raise no tide", () => {
    const facts = [fact({ type: "coexisting", player_id: "p1", value: "wellon", position: "102" })];
    expect(momentsForEntry(entry(facts, "godmode"), isHero)).toEqual([]);
  });
});
