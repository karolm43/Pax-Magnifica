import { act, render } from "@testing-library/react";
import { createElement } from "react";
import { afterEach, describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact } from "@/api/useBoardEditor";
import { BattleSignatureFx } from "@/domains/battle/BattleSignatureFx";
import { BATTLE_MARKS, useBattleSignatureFx } from "@/domains/battle/battleSignatureStore";
import { SIGNATURE_GLYPHS } from "@/shared/ui/SignatureMarks/SignatureMarks";
import { HERO_BOARD_FX } from "./heroBoardFx";
import { HERO_BATTLE_FX, heroBattleRecipe, heroMapUnits } from "./heroBattleFx";
import { momentsForEntry, SLEEPER_TAKEN } from "./keyMoments";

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

afterEach(() => act(() => useBattleSignatureFx.getState().stop()));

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

  it("a placement batch plays the weld with one plate set per ship it took", () => {
    // The engine reports each batch of ships Sleeper Cell places in a later entry of its own
    // (`_place_sleepers`, T-0172) - the hero moment comes from that note, not from the purge.
    const [hero] = momentsForEntry(
      entry([
        fact({
          type: "ability_used",
          player_id: "p1",
          value: "leaders:mentakhero",
          detail: "Sleeper Cell: ships taken",
          position: "102",
          victim: "p2",
          units: { destroyer: 2, cruiser: 1 },
          lost: { destroyer: 2, cruiser: 1 },
          marker: SLEEPER_TAKEN,
        }),
      ]),
      isHero,
    );
    expect(hero).toMatchObject({
      kind: "hero",
      leaderId: "mentakhero",
      victim: "p2",
      lost: { destroyer: 2, cruiser: 1 },
      battleOnly: true,
    });
    const recipe = heroBattleRecipe("mentakhero", true)!;
    expect(recipe.mark).toBe("salvage");
    // What `KeyMomentStage` hands the battle layer for a hero (T-0162): the owner's colour and the
    // note's wrecks, which the glyph hauls in one plate set per ship.
    act(() =>
      useBattleSignatureFx.getState().play({
        component: "leaders:mentakhero",
        recipe,
        faction: "mentak",
        color: "red",
        units: null,
        lost: hero.kind === "hero" ? hero.lost ?? null : null,
        victim: { faction: "sol", color: "blue" },
      }),
    );
    const { container } = render(
      createElement(BattleSignatureFx, { attackerFaction: "mentak", defenderFaction: "sol" }),
    );
    expect(container.querySelectorAll('[data-sig="salvage"] [data-part="plates"]')).toHaveLength(3);
    expect(container.querySelectorAll('[data-sig="salvage"] [data-part="berth"]')).toHaveLength(0);
  });

  it("another hero's later note never replays its purge scene", () => {
    // Guard for the T-0172 review: at least seven heroes write their own `ability_used` note in a
    // later entry (Kyver, Homesick Phantom, Dimensional Anchor, Operation Archon, PAX Letnev,
    // Direct Hit, PAX Sardakk, Deepwrought). Only the `sleeper_taken` marker asks for the hero
    // scene; every other note stays the ordinary feed line.
    const isAnyHero = (id: string) => id.includes("hero");
    const laterNotes = [
      "yssarilhero",
      "crimsonhero",
      "cabalhero",
      "keleresheroodlynn",
      "letnevhero",
      "mentakhero", // Direct Hit placements carry no marker yet
      "sardakkhero",
      "deepwroughthero",
    ];
    for (const hero of laterNotes) {
      const moments = momentsForEntry(
        entry([fact({ type: "ability_used", player_id: "p1", value: `leaders:${hero}`, position: "102" })]),
        isAnyHero,
      );
      expect(moments.some((m) => m.kind === "hero"), hero).toBe(false);
    }
    // The marker is what asks for the continuation.
    const [marked] = momentsForEntry(
      entry([
        fact({
          type: "ability_used",
          player_id: "p1",
          value: "leaders:mentakhero",
          position: "102",
          marker: SLEEPER_TAKEN,
        }),
      ]),
      isAnyHero,
    );
    expect(marked).toMatchObject({ kind: "hero", leaderId: "mentakhero" });
  });
});
