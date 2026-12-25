import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact, ActivityKind } from "@/api/useBoardEditor";
import type { Tile } from "@/entities/game/types";
import { HERO_BOARD_FX, fxTargets } from "./heroBoardFx";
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
    // T-0162: the two Seraphs (shared glyph), no board-wide flash (tone rule).
    expect(recipe.mark).toBe("seraphs");
    expect(recipe.flashAt).toBeUndefined();
    expect(recipe.sounds?.every((s) => s.at < recipe.ms)).toBe(true);
    const owner = { faction: "bastion", color: null, areas: hero.kind === "hero" ? hero.areas : [] };
    expect(fxTargets(recipe, [tile("101"), tile("102")], owner, null)).toEqual(["102"]);
  });

  it("a galvanized token placed keeps its feed line but plays no board moment", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "galvanized", player_id: "p2", value: "cruiser", detail: "space", position: "102", delta: 1 }),
      ]),
      isHero,
    );
    expect(moments).toEqual([]);
    // The tokens are on the board from the feed entry itself (`UnitStack`, `GalvanizeBadge`).
  });

  it("The Icon rallies just the produced fleet, in source to destination order", () => {
    const moments = momentsForEntry(
      entry([fact({
        type: "icon_rally", player_id: "p1", value: "101", detail: "103",
        units: { cruiser: 1, destroyer: 2 },
      })], "tactical"),
      isHero,
    );
    expect(moments).toMatchObject([{
      boardMark: "icon", positions: ["101", "103"], player: "p1",
      units: [{ units: { cruiser: 1, destroyer: 2 } }],
    }]);
  });

  it("God-Mode edits galvanize nothing on the board", () => {
    const facts = [
      fact({ type: "galvanized", player_id: "p2", value: "cruiser", detail: "space", position: "102" }),
    ];
    expect(momentsForEntry(entry(facts, "godmode"), isHero)).toEqual([]);
  });
});
