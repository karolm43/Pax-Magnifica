import { describe, expect, it } from "vitest";

import { getLeaderById } from "@/entities/lookup/leaders";
import { BATTLE_MARKS } from "@/domains/battle/battleSignatureStore";
import { SIGNATURE_FX, isBattleRecipe, signatureRecipe, surfaceRecipe } from "./signatureFx";

/** A signature must name a real component: `abilities:`, `units:`, `technologies:`, `breakthroughs:`,
 * `promissory_notes:` or a non-hero `leaders:` id. */
const COMPONENT = /^(abilities|units|technologies|breakthroughs|promissory_notes|leaders|relics):[a-z0-9_-]+$/;

/** Micro marks: no dim, no sweep, and never longer than the queue's own limit (RULES.md 64.5). */
const MICRO_MAX_MS = 1200;

describe("signature FX registry (RULES.md 64.5)", () => {
  for (const [component, fx] of Object.entries(SIGNATURE_FX)) {
    describe(component, () => {
      it("names a known component and is not a hero", () => {
        expect(component).toMatch(COMPONENT);
        if (component.startsWith("leaders:")) {
          const leader = getLeaderById(component.slice("leaders:".length));
          expect(leader?.type).not.toBe("hero");
        }
      });

      it("has a tier and a real duration", () => {
        expect(["A", "B"]).toContain(fx.tier);
        expect(fx.recipe.ms).toBeGreaterThan(0);
      });

      it("keeps a micro mark short and undimmed", () => {
        if (fx.tier !== "B") return;
        expect(fx.recipe.ms).toBeLessThanOrEqual(MICRO_MAX_MS);
        expect(fx.recipe.dim ?? 0).toBe(0);
        expect("sweep" in fx.recipe ? fx.recipe.sweep : undefined).toBeUndefined();
      });

      it("names a real surface (map tile or battle panel)", () => {
        if (!isBattleRecipe(fx.recipe)) return;
        expect(BATTLE_MARKS).toContain(fx.recipe.mark);
        expect(["self", "foe", "center"]).toContain(fx.recipe.battle.anchor);
      });
    });
  }

  it("answers only for registered components", () => {
    expect(signatureRecipe("abilities:definitely-not-a-thing")).toBeUndefined();
    for (const component of Object.keys(SIGNATURE_FX)) {
      expect(signatureRecipe(component)).toBe(SIGNATURE_FX[component]);
    }
  });

  it("Indoctrination and Edict resolve inside the battle window, on the rival's side", () => {
    for (const id of ["abilities:indoctrination", "abilities:edict"] as const) {
      const recipe = SIGNATURE_FX[id].recipe;
      expect(isBattleRecipe(recipe)).toBe(true);
      if (isBattleRecipe(recipe)) expect(recipe.battle.anchor).toBe("foe");
    }
  });

  it("a signature that does not fire in a combat stays on the map", () => {
    expect(isBattleRecipe(SIGNATURE_FX["abilities:star_forge"].recipe)).toBe(false);
    expect(isBattleRecipe(SIGNATURE_FX["abilities:assimilate"].recipe)).toBe(false);
    expect(isBattleRecipe(SIGNATURE_FX["abilities:liberate"].recipe)).toBe(false);
  });

  it("Watcher uses the battle window while it is open and the map otherwise", () => {
    const watcher = SIGNATURE_FX["units:empyrean_mech"];
    const inBattle = surfaceRecipe(watcher, true);
    const onMap = surfaceRecipe(watcher, false);
    expect(inBattle && isBattleRecipe(inBattle)).toBe(true);
    expect(onMap && isBattleRecipe(onMap)).toBe(false);
    if (inBattle && isBattleRecipe(inBattle)) {
      expect(inBattle.mark).toBe("watcher");
      expect(inBattle.battle.anchor).toBe("self");
    }
  });
});
