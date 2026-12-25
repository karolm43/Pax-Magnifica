import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact, ActivityKind } from "@/api/useBoardEditor";
import type { Tile } from "@/entities/game/types";
import {
  HERO_BOARD_FX,
  OBSIDIAN_BOARD_FX,
  ORCHESTRA_BEATS,
  coversForQueue,
  fxTargets,
} from "./heroBoardFx";
import { momentsForEntry } from "./keyMoments";

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

function entry(facts: ActivityFact[], kind: ActivityKind = "misc"): ActivityEntry {
  return {
    seq: 44,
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
  };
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
    // The home keeps showing the Firmament side until the slab over it is edge-on.
    expect(coversForQueue(moments)).toEqual({ "104": "96a" });
    expect(OBSIDIAN_BOARD_FX.orchestra.revealAt).toBe(ORCHESTRA_BEATS.turn);
  });

  it("The Blade's Orchestra: the plot count comes from the owner's plot_revealed facts", () => {
    const [moment] = momentsForEntry(
      entry([
        fact({ type: "obsidian_fx", player_id: "p1", value: "104", detail: "obsidian_orchestra" }),
        fact({ type: "plot_revealed", player_id: "p1", value: "seethe", delta: 1 }),
        fact({ type: "plot_revealed", player_id: "p1", value: "extract", delta: 2 }),
        fact({ type: "plot_revealed", player_id: "p1", value: "assassinate", delta: 3 }),
        // Somebody else's plot in the same entry is not the Obsidian's.
        fact({ type: "plot_revealed", player_id: "p2", value: "seethe", delta: 4 }),
      ]),
      isHero,
    );
    expect(moment.kind === "obsidian" && moment.plots).toBe(3);
  });

  it("The Blade's Orchestra: three beats with a low, heavy sound and a quake on the landing and the cut", () => {
    const recipe = OBSIDIAN_BOARD_FX.orchestra;
    const { land, plots, taut, cut } = ORCHESTRA_BEATS;
    // Longer than an ordinary signature, no idle loop beyond it, no flash (tone rule).
    expect(recipe.ms).toBeGreaterThanOrEqual(7000);
    expect(recipe.ms).toBeLessThanOrEqual(9000);
    expect(recipe.flashAt).toBeUndefined();
    expect(recipe.dim).toBeGreaterThanOrEqual(0.55);
    expect(recipe.sweep).toBe("mist");
    expect(recipe.quake?.map((q) => q.at)).toEqual([land, cut]);
    const at = (ms: number) => recipe.sounds?.filter((s) => s.at === ms) ?? [];
    for (const beat of [land, plots, cut]) {
      expect(at(beat).length, `sound on ${beat}`).toBeGreaterThan(0);
      // Low: every sample on a beat is pitched down.
      expect(at(beat).every((s) => (s.rate ?? 1) <= 0.6)).toBe(true);
    }
    expect(at(taut).length).toBe(1);
    // One cut beat, however many puppets: the sounds do not depend on the areas.
    expect(recipe.sounds?.some((s) => s.pod !== undefined)).toBe(false);
  });

  it("defaults to the Firmament -> Obsidian pair when the flip fact is missing", () => {
    const [moment] = momentsForEntry(
      entry([fact({ type: "obsidian_fx", player_id: "p1", value: "104", detail: "obsidian_orchestra" })]),
      isHero,
    );
    expect(moment.kind === "obsidian" && [moment.from, moment.to]).toEqual(["firmament", "obsidian"]);
  });

  it("Seethe consumes the reported garrison on the revealed planet only", () => {
    const moments = momentsForEntry(
      entry([fact({
        type: "obsidian_fx", player_id: "p1", value: "101", detail: "obsidian_seethe",
        planet: "arinam", units: { infantry: 2, pds: 1 },
      })]),
      isHero,
    );
    expect(moments).toMatchObject([{
      boardMark: "seethe", positions: ["101"], planets: ["arinam"], victim: null,
      units: [{ planet: "arinam", units: { infantry: 2, pds: 1 } }],
    }]);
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
