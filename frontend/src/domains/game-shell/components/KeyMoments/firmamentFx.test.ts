import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact } from "@/api/useBoardEditor";
import type { Tile } from "@/entities/game/types";
import { HERO_BOARD_FX, OBSIDIAN_BOARD_FX, coversForQueue, fxTargets } from "./heroBoardFx";
import { momentsForEntry } from "./keyMoments";

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

function entry(facts: ActivityFact[], kind = "component"): ActivityEntry {
  return {
    seq: 44,
    is_current: true,
    created_at: null,
    activity: {
      kind,
      action: "faction-component.play",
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

const tile = (position: string): Tile =>
  ({ position, systemId: "19", unitsByFaction: {}, planets: {}, properties: { x: 0, y: 0 } }) as unknown as Tile;

const isHero = (id: string) => id.endsWith("hero");

describe("Firmament / Obsidian board effects (RULES.md 62.30)", () => {
  it("The Blade's Orchestra: one moment with the home flip and the puppets", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "faction_flipped", player_id: "p1", value: "obsidian", detail: "firmament", position: "104" }),
        fact({ type: "tile_replaced", value: "104", detail: "96a>96b" }),
        fact({ type: "obsidian_fx", player_id: "p1", value: "104", detail: "obsidian_orchestra" }),
        fact({ type: "obsidian_fx", player_id: "p1", value: "105", detail: "obsidian_marionette" }),
        fact({ type: "obsidian_fx", player_id: "p1", value: "106", detail: "obsidian_marionette" }),
      ]),
      isHero,
    );
    expect(moments).toEqual([
      {
        kind: "obsidian",
        seq: 44,
        player: "p1",
        fx: "orchestra",
        position: "104",
        puppets: ["105", "106"],
        replaced: [{ position: "104", from: "96a" }],
        from: "firmament",
        to: "obsidian",
      },
    ]);
    // The home keeps showing the Firmament side until the flip under the flash.
    expect(coversForQueue(moments)).toEqual({ "104": "96a" });
    expect(OBSIDIAN_BOARD_FX.orchestra.revealAt).toBe(OBSIDIAN_BOARD_FX.orchestra.flashAt);
  });

  it("defaults to the Firmament -> Obsidian pair when the flip fact is missing", () => {
    const [moment] = momentsForEntry(
      entry([fact({ type: "obsidian_fx", player_id: "p1", value: "104", detail: "obsidian_orchestra" })]),
      isHero,
    );
    expect(moment.kind === "obsidian" && [moment.from, moment.to]).toEqual(["firmament", "obsidian"]);
  });

  it("Seethe burns the chosen system", () => {
    const moments = momentsForEntry(
      entry([fact({
        type: "obsidian_fx", player_id: "p1", value: "101", detail: "obsidian_seethe",
        planet: "arinam", units: { infantry: 2, pds: 1 },
      })]),
      isHero,
    );
    expect(moments).toEqual([
      {
        kind: "obsidian", seq: 44, player: "p1", fx: "seethe", position: "101", puppets: [],
        planet: "arinam", units: { infantry: 2, pds: 1 },
      },
    ]);
  });

  it("the heroes aim at their own areas with their own marks", () => {
    const [coil] = momentsForEntry(
      entry([
        fact({ type: "leader", player_id: "p1", value: "firmamenthero", detail: "purged" }),
        fact({ type: "area", player_id: "p1", value: "105", detail: "firmament_coil" }),
      ]),
      isHero,
    );
    expect(coil.kind === "hero" && coil.areas?.map((a) => a.position)).toEqual(["105"]);
    const owner = { faction: "firmament", color: null, areas: coil.kind === "hero" ? coil.areas : [] };
    expect(fxTargets(HERO_BOARD_FX.firmamenthero, [tile("104"), tile("105")], owner, null)).toEqual(["105"]);
    expect(HERO_BOARD_FX.firmamenthero.mark).toBe("coil");
    expect(HERO_BOARD_FX.obsidianhero.mark).toBe("eternity");
    expect(HERO_BOARD_FX.obsidianhero.area?.kinds).toEqual(["obsidian_eternity"]);
    const marks = Object.entries(HERO_BOARD_FX)
      .filter(([id]) => id !== "firmamenthero" && id !== "obsidianhero")
      .map(([, r]) => r.mark);
    expect(marks).not.toContain("coil");
    expect(marks).not.toContain("eternity");
  });

  it("every recipe has sounds that end with it", () => {
    for (const recipe of [
      ...Object.values(OBSIDIAN_BOARD_FX),
      HERO_BOARD_FX.firmamenthero,
      HERO_BOARD_FX.obsidianhero,
    ]) {
      expect(recipe.sounds?.length).toBeGreaterThan(2);
      expect(recipe.sounds?.every((s) => s.at < recipe.ms)).toBe(true);
    }
  });

  it("God-Mode edits play nothing", () => {
    const fx = fact({ type: "obsidian_fx", player_id: "p1", value: "101", detail: "obsidian_seethe" });
    expect(momentsForEntry(entry([fx], "godmode"), isHero)).toEqual([]);
  });
});
