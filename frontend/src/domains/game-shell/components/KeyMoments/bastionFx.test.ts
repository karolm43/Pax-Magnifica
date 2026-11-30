import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact } from "@/api/useBoardEditor";
import type { Tile } from "@/entities/game/types";
import { GALVANIZE_BOARD_FX, HERO_BOARD_FX, ICON_BOARD_FX, fxTargets } from "./heroBoardFx";
import { momentsForEntry } from "./keyMoments";

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

function entry(facts: ActivityFact[], kind = "combat"): ActivityEntry {
  return {
    seq: 21,
    is_current: true,
    created_at: null,
    activity: {
      kind,
      action: "offer.accept",
      actor_id: "p1",
      target_id: null,
      subject: null,
      detail: null,
      round: 3,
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

describe("Last Bastion board effects (RULES.md 62.27)", () => {
  it("Apollo strikes the system where the galvanized unit fell, with its own mark", () => {
    const [hero] = momentsForEntry(
      entry([
        fact({ type: "leader", player_id: "p1", value: "bastionhero", detail: "purged" }),
        fact({ type: "area", player_id: "p1", value: "102", detail: "bastion_apollo" }),
        fact({ type: "area", player_id: "p2", value: "102", detail: "loss" }),
      ]),
      isHero,
    );
    expect(hero.kind).toBe("hero");
    const recipe = HERO_BOARD_FX.bastionhero;
    expect(recipe.mark).toBe("apollo");
    expect(recipe.flashAt).toBeLessThan(recipe.ms);
    expect(recipe.sounds?.every((s) => s.at < recipe.ms)).toBe(true);
    const owner = { faction: "bastion", color: null, areas: hero.kind === "hero" ? hero.areas : [] };
    expect(fxTargets(recipe, [tile("101"), tile("102")], owner, null)).toEqual(["102"]);
  });

  it("a galvanize token placed is a board moment in its system", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "galvanized", player_id: "p2", value: "cruiser", detail: "space", position: "102", delta: 1 }),
      ]),
      isHero,
    );
    expect(moments).toEqual([
      { kind: "galvanize", seq: 21, player: "p2", position: "102", unit: "cruiser", count: 1 },
    ]);
    expect(GALVANIZE_BOARD_FX.mark).toBe("galvanize");
    const owner = { faction: null, color: null, areas: [{ position: "102", self: true, kind: "gain" as const }] };
    expect(fxTargets(GALVANIZE_BOARD_FX, [tile("101"), tile("102")], owner, null)).toEqual(["102"]);
  });

  it("The Icon's rally joins the producing system and the rally system", () => {
    const moments = momentsForEntry(
      entry([fact({ type: "icon_rally", player_id: "p1", value: "101", detail: "103" })], "tactical"),
      isHero,
    );
    expect(moments).toEqual([{ kind: "icon", seq: 21, player: "p1", from: "101", to: "103" }]);
    expect(ICON_BOARD_FX.mark).toBe("icon");
  });

  it("God-Mode edits galvanize nothing on the board", () => {
    const facts = [
      fact({ type: "galvanized", player_id: "p2", value: "cruiser", detail: "space", position: "102" }),
    ];
    expect(momentsForEntry(entry(facts, "godmode"), isHero)).toEqual([]);
  });
});
