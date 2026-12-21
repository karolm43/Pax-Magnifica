import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact, ActivityKind } from "@/api/useBoardEditor";
import type { Tile } from "@/entities/game/types";
import { HERO_BOARD_FX, RALNEL_BOARD_FX, fxTargets } from "./heroBoardFx";
import { momentsForEntry } from "./keyMoments";

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

function entry(facts: ActivityFact[], kind: ActivityKind = "tactical"): ActivityEntry {
  return {
    seq: 31,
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

describe("Ral Nel Consortium board effects (RULES.md 62.29)", () => {
  it("Signal Intrusion plays over the Ral Nel systems with its own mark", () => {
    const [hero] = momentsForEntry(
      entry([
        fact({ type: "leader", player_id: "p1", value: "ralnelhero", detail: "purged" }),
        fact({ type: "area", player_id: "p1", value: "301", detail: "ralnel_signal" }),
        fact({ type: "area", player_id: "p1", value: "102", detail: "ralnel_signal" }),
      ]),
      isHero,
    );
    expect(hero.kind === "hero" && hero.areas?.map((a) => a.position)).toEqual(["301", "102"]);
    const recipe = HERO_BOARD_FX.ralnelhero;
    expect(recipe.mark).toBe("signal");
    expect(recipe.sweep).toBe("static");
    const others = Object.entries(HERO_BOARD_FX).filter(([id]) => id !== "ralnelhero");
    expect(others.some(([, r]) => r.mark === "signal")).toBe(false);
    const owner = { faction: "ralnel", color: null, areas: hero.kind === "hero" ? hero.areas : [] };
    expect(fxTargets(recipe, [tile("101"), tile("102"), tile("301")], owner, null).sort()).toEqual([
      "102",
      "301",
    ]);
  });

  it("Survival Instinct and Last Dispatch are board moments; landed structures are not", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "survival_instinct", player_id: "p1", value: "102", detail: "103", delta: 2 }),
        fact({
          type: "structures_landed",
          player_id: "p1",
          value: "vefutii",
          detail: "space",
          position: "102",
          delta: 1,
        }),
        fact({ type: "last_dispatch", player_id: "p1", value: "cruiser", detail: "p2", position: "104" }),
      ]),
      isHero,
    );
    expect(moments).toEqual([
      { kind: "ralnel", seq: 31, player: "p1", fx: "survival", position: "102", from: "103", count: 2 },
      { kind: "ralnel", seq: 31, player: "p1", fx: "dispatch", position: "104", from: null, count: 1 },
    ]);
    // The feed line of Miniaturization / Nano-Link Permit stays (`describeActivity`).
    expect(moments.some((m) => m.kind === "ralnel" && m.fx === "dispatch")).toBe(true);
  });

  it("every recipe aims at its own systems and its sounds end with it", () => {
    for (const recipe of [...Object.values(RALNEL_BOARD_FX), HERO_BOARD_FX.ralnelhero]) {
      expect(recipe.sounds?.length).toBeGreaterThan(1);
      expect(recipe.sounds?.every((s) => s.at < recipe.ms)).toBe(true);
    }
    const two = {
      faction: null,
      color: null,
      areas: [
        { position: "103", self: true, kind: "gain" as const },
        { position: "102", self: true, kind: "gain" as const },
      ],
    };
    const tiles = [tile("101"), tile("102"), tile("103")];
    expect(fxTargets(RALNEL_BOARD_FX.survival, tiles, two, null).sort()).toEqual(["102", "103"]);
    const one = { ...two, areas: [two.areas[1]] };
    expect(fxTargets(RALNEL_BOARD_FX.dispatch, [tile("101"), tile("102")], one, null)).toEqual(["102"]);
  });

  it("God-Mode edits play nothing", () => {
    const moved = fact({ type: "survival_instinct", player_id: "p1", value: "102", detail: "103" });
    expect(momentsForEntry(entry([moved], "godmode"), isHero)).toEqual([]);
  });
});
