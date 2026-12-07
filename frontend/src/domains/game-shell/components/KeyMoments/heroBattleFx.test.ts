import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact } from "@/api/useBoardEditor";
import { BATTLE_MARKS } from "@/domains/battle/battleSignatureStore";
import { SIGNATURE_GLYPHS } from "@/shared/ui/SignatureMarks/SignatureMarks";
import { HERO_BOARD_FX } from "./heroBoardFx";
import { HERO_BATTLE_FX, heroBattleRecipe, heroMapUnits } from "./heroBattleFx";
import { momentsForEntry } from "./keyMoments";

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

const entry = (facts: ActivityFact[]): ActivityEntry =>
  ({
    seq: 40,
    is_current: true,
    created_at: null,
    activity: {
      kind: "combat",
      action: "offer.accept",
      actor_id: "p1",
      target_id: null,
      subject: null,
      detail: null,
      round: 3,
      phase: "action",
      facts,
    },
  }) as ActivityEntry;

const isHero = (id: string) => id.endsWith("hero");

describe("heroes inside the battle window (T-0162)", () => {
  it("Lyra Keen and Ipswitch each have a battle recipe drawing the same glyph as on the map", () => {
    expect(Object.keys(HERO_BATTLE_FX).sort()).toEqual(["bastionhero", "mentakhero"]);
    for (const [hero, recipe] of Object.entries(HERO_BATTLE_FX)) {
      expect(recipe.mark, hero).toBe(HERO_BOARD_FX[hero].mark);
      expect(BATTLE_MARKS, hero).toContain(recipe.mark);
      expect(SIGNATURE_GLYPHS, hero).toContain(recipe.mark);
      expect(recipe.sounds?.every((s) => s.at < recipe.ms), hero).toBe(true);
      // Tone rule: a hero's weight, not a micro mark; one tone, no board-wide flash.
      expect(recipe.ms, hero).toBeGreaterThanOrEqual(4000);
      expect(recipe.dim ?? 0, hero).toBeLessThanOrEqual(0.45);
    }
    expect(HERO_BOARD_FX.bastionhero.mark).toBe("seraphs");
    expect(HERO_BOARD_FX.mentakhero.mark).toBe("salvage");
    // Apollo strikes the rival's pieces; Sleeper Cell hauls wrecks back to the Mentak fleet.
    expect(HERO_BATTLE_FX.bastionhero.battle.anchor).toBe("foe");
    expect(HERO_BATTLE_FX.mentakhero.battle.anchor).toBe("self");
  });

  it("the battle recipe is used only while the battle window is open", () => {
    expect(heroBattleRecipe("bastionhero", true)).toBe(HERO_BATTLE_FX.bastionhero);
    expect(heroBattleRecipe("bastionhero", false)).toBeUndefined();
    expect(heroBattleRecipe("mentakhero", true)).toBe(HERO_BATTLE_FX.mentakhero);
    // A hero without a battle version keeps its map recipe even in a combat.
    expect(heroBattleRecipe("saarhero", true)).toBeUndefined();
  });

  it("the hero moment carries whose pieces its own note took and which ones", () => {
    const [hero] = momentsForEntry(
      entry([
        fact({ type: "leader", player_id: "p1", value: "bastionhero", detail: "purged" }),
        fact({
          type: "ability_used",
          player_id: "p1",
          value: "leaders:bastionhero",
          position: "102",
          victim: "p2",
          lost: { destroyer: 2, infantry: 1 },
        }),
        // Another component's note in the same entry is not the hero's.
        fact({ type: "ability_used", player_id: "p1", value: "abilities:galvanize", lost: { cruiser: 1 } }),
      ]),
      isHero,
    );
    expect(hero).toMatchObject({ kind: "hero", leaderId: "bastionhero", victim: "p2", lost: { destroyer: 2, infantry: 1 } });
  });

  it("Ipswitch at combat start: the note names the rival but no ship is taken yet", () => {
    const [hero] = momentsForEntry(
      entry([
        fact({ type: "leader", player_id: "p1", value: "mentakhero", detail: "purged" }),
        fact({ type: "ability_used", player_id: "p1", value: "leaders:mentakhero", position: "102", victim: "p2" }),
      ]),
      isHero,
    );
    expect(hero).toMatchObject({ kind: "hero", victim: "p2" });
    expect(hero.kind === "hero" ? hero.lost : "x").toBeUndefined();
  });

  it("on the map the taken pieces travel as the mark's units, only for these heroes", () => {
    expect(heroMapUnits("bastionhero", { destroyer: 2 })).toEqual([{ planet: null, units: { destroyer: 2 } }]);
    expect(heroMapUnits("mentakhero", undefined)).toBeUndefined();
    expect(heroMapUnits("saarhero", { infantry: 2 })).toBeUndefined();
  });
});
