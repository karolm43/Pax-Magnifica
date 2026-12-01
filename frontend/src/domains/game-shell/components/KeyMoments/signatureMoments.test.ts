import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ActivityEntry, ActivityFact } from "@/api/boardQueries";
import { momentsForEntry } from "./keyMoments";

/**
 * The registry is empty until the faction blocks land (F1-F5), so the moment logic is tested
 * against a stubbed registry: this file checks the PLUMBING, `tests/test_signature_fx_guard.py`
 * and `signatureFx.test.ts` check the real recipes.
 */
const registry = vi.hoisted(() => ({ recipes: {} as Record<string, unknown> }));

vi.mock("./signatureFx", () => ({
  signatureRecipe: (component: string) => registry.recipes[component],
}));

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

function entry(
  facts: ActivityFact[],
  kind: ActivityEntry["activity"]["kind"] = "tactical",
): ActivityEntry {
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
      round: 3,
      phase: "action",
      facts,
    },
  };
}

const note = (value: string, player: string | null = "p1", position: string | null = null) =>
  fact({ type: "ability_used", value, player_id: player, position });

const isHero = (id: string) => id === "letnevhero";

beforeEach(() => {
  registry.recipes = {
    "abilities:star_forge": { tier: "A", recipe: { target: "units", mark: "nova", ms: 2400 } },
    "leaders:someagent": { tier: "B", recipe: { target: "units", mark: "bloom", ms: 900 } },
  };
});

describe("signature moments (RULES.md 64.5)", () => {
  it("a known component with a system becomes one signature moment in that system", () => {
    const moments = momentsForEntry(entry([note("abilities:star_forge", "p1", "105")]), isHero);
    expect(moments).toEqual([
      {
        kind: "signature",
        seq: 11,
        player: "p1",
        ability: "abilities:star_forge",
        positions: ["105"],
      },
    ]);
  });

  it("several notes of one component collapse into one moment with every system", () => {
    const moments = momentsForEntry(
      entry([
        note("abilities:star_forge", "p1", "105"),
        note("abilities:star_forge", "p1", "106"),
        note("abilities:star_forge", "p1", "105"),
      ]),
      isHero,
    );
    expect(moments).toHaveLength(1);
    expect(moments[0]).toMatchObject({ kind: "signature", positions: ["105", "106"] });
  });

  it("a note without a system still animates - the recipe then picks its own target", () => {
    const moments = momentsForEntry(entry([note("abilities:star_forge")]), isHero);
    expect(moments).toEqual([
      { kind: "signature", seq: 11, player: "p1", ability: "abilities:star_forge", positions: [] },
    ]);
  });

  it("hero notes are left to the hero scene, other leaders may animate", () => {
    const hero = momentsForEntry(entry([note("leaders:letnevhero")]), isHero);
    expect(hero).toEqual([]);
    const agent = momentsForEntry(entry([note("leaders:someagent")]), isHero);
    expect(agent).toHaveLength(1);
  });

  it("components without a recipe, notes without a player and God-Mode edits do not animate", () => {
    expect(momentsForEntry(entry([note("abilities:unknown")]), isHero)).toEqual([]);
    expect(momentsForEntry(entry([note("abilities:star_forge", null)]), isHero)).toEqual([]);
    expect(
      momentsForEntry(entry([note("abilities:star_forge", "p1", "105")], "godmode"), isHero),
    ).toEqual([]);
  });

  it("other moments of the same entry keep their order around the signature", () => {
    const moments = momentsForEntry(
      entry([
        fact({ type: "fracture_entered", player_id: "p2" }),
        note("abilities:star_forge", "p1", "105"),
      ]),
      isHero,
    );
    // Fracture always closes the batch (a breakthrough plays first, RULES.md 64.2).
    expect(moments.map((m) => m.kind)).toEqual(["signature", "fracture"]);
  });
});
