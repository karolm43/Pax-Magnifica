import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ActivityEntry, ActivityFact } from "@/api/boardQueries";
import { momentsForEntry, SLEEPER_TAKEN } from "./keyMoments";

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
  position: null,
  planet: null,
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

const note = (
  value: string,
  player: string | null = "p1",
  position: string | null = null,
  planet: string | null = null,
  units: Record<string, number> | null = null,
  victim: string | null = null,
  lost: Record<string, number> | null = null,
  marker: string | null = null,
) =>
  fact({ type: "ability_used", value, player_id: player, position, planet, units, victim, lost, marker });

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
        planets: [],
        units: [],
        victim: null,
        lost: null,
      },
    ]);
  });

  it("the note's planet rides along - the mark goes on the planet, not the tile centre", () => {
    const moments = momentsForEntry(
      entry([note("abilities:star_forge", "p1", "105", "arinam")]),
      isHero,
    );
    expect(moments[0]).toMatchObject({ kind: "signature", positions: ["105"], planets: ["arinam"] });
  });

  it("several notes of one component collapse into one moment with every system and planet", () => {
    const moments = momentsForEntry(
      entry([
        note("abilities:star_forge", "p1", "105", "arinam"),
        note("abilities:star_forge", "p1", "106", "meer"),
        note("abilities:star_forge", "p1", "105", "arinam"),
      ]),
      isHero,
    );
    expect(moments).toHaveLength(1);
    expect(moments[0]).toMatchObject({
      kind: "signature",
      positions: ["105", "106"],
      planets: ["arinam", "meer"],
    });
  });

  it("a note without a system still animates - the recipe then picks its own target", () => {
    const moments = momentsForEntry(entry([note("abilities:star_forge")]), isHero);
    expect(moments).toEqual([
      {
        kind: "signature",
        seq: 11,
        player: "p1",
        ability: "abilities:star_forge",
        positions: [],
        planets: [],
        units: [],
        victim: null,
        lost: null,
      },
    ]);
  });

  it("hero notes are left to the hero scene, other leaders may animate", () => {
    // A hero's own note opens the hero scene only when it carries a marker that asks for it
    // (Sleeper Cell's taken ships, T-0172); a plain hero note is not a purge replay.
    const hero = momentsForEntry(entry([note("leaders:letnevhero")]), isHero);
    expect(hero).toEqual([]);
    const agent = momentsForEntry(entry([note("leaders:someagent")]), isHero);
    expect(agent).toHaveLength(1);
    expect(agent[0].kind).toBe("signature");
  });

  it("a marked hero note continues its own scene instead of the signature glyph", () => {
    const moments = momentsForEntry(
      entry([note("leaders:letnevhero", "p1", "105", null, null, "p2", { cruiser: 1 }, SLEEPER_TAKEN)]),
      isHero,
    );
    expect(moments).toHaveLength(1);
    expect(moments[0]).toMatchObject({
      kind: "hero",
      leaderId: "letnevhero",
      victim: "p2",
      lost: { cruiser: 1 },
    });
  });

  it("components without a recipe, notes without a player and God-Mode edits do not animate", () => {
    expect(momentsForEntry(entry([note("abilities:unknown")]), isHero)).toEqual([]);
    expect(momentsForEntry(entry([note("abilities:star_forge", null)]), isHero)).toEqual([]);
    expect(
      momentsForEntry(entry([note("abilities:star_forge", "p1", "105")], "godmode"), isHero),
    ).toEqual([]);
  });

  it("each note carries the units it placed, per planet; {} says nothing was placed", () => {
    registry.recipes["abilities:awaken"] = {
      tier: "B",
      recipe: { target: "units", mark: "sleeper", ms: 900 },
    };
    const moments = momentsForEntry(
      entry([
        note("abilities:awaken", "p1", "105", "arinam", { pds: 1 }),
        note("abilities:awaken", "p1", "105", "meer", { mech: 1, infantry: 1 }),
        note("abilities:star_forge", "p1", "105", null, {}),
        note("abilities:star_forge", "p1", "105"), // an old entry: no field
      ]),
      isHero,
    );
    expect(moments[0]).toMatchObject({
      ability: "abilities:awaken",
      planets: ["arinam", "meer"],
      units: [
        { planet: "arinam", units: { pds: 1 } },
        { planet: "meer", units: { mech: 1, infantry: 1 } },
      ],
    });
    // `{}` is kept as a fact; a missing field adds no entry (the glyph keeps its default).
    expect(moments[1]).toMatchObject({
      ability: "abilities:star_forge",
      units: [{ planet: null, units: {} }],
    });
  });

  it("the note's victim rides along - the mark shows whose piece it took, not a guess", () => {
    registry.recipes["abilities:indoctrination"] = {
      tier: "A",
      recipe: { battle: { anchor: "foe" }, mark: "indoctrinate", ms: 2800 },
    };
    const moments = momentsForEntry(
      entry([note("abilities:indoctrination", "p1", "105", "meer", { infantry: 1 }, "p2")]),
      isHero,
    );
    expect(moments[0]).toMatchObject({
      kind: "signature",
      ability: "abilities:indoctrination",
      victim: "p2",
      units: [{ planet: "meer", units: { infantry: 1 } }],
    });
    // An old entry without the field keeps a null victim (the mark keeps its own guess).
    const old = momentsForEntry(
      entry([note("abilities:indoctrination", "p1", "105", "meer")]),
      isHero,
    );
    expect(old[0]).toMatchObject({ victim: null });
  });

  it("the units the signature destroyed ride along, summed; an old entry keeps null", () => {
    registry.recipes["technologies:exo2"] = {
      tier: "A",
      recipe: { battle: { anchor: "foe" }, mark: "exotrireme", ms: 2800 },
    };
    const moments = momentsForEntry(
      entry([
        note("technologies:exo2", "p1", "105", null, null, "p2", { cruiser: 1 }),
        note("technologies:exo2", "p1", "105", null, null, "p2", { destroyer: 1 }),
      ]),
      isHero,
    );
    expect(moments[0]).toMatchObject({
      kind: "signature",
      ability: "technologies:exo2",
      victim: "p2",
      lost: { cruiser: 1, destroyer: 1 },
    });
    // An old entry without the field keeps null (the glyph keeps its silhouette).
    const old = momentsForEntry(
      entry([note("technologies:exo2", "p1", "105")]),
      isHero,
    );
    expect(old[0]).toMatchObject({ lost: null });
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
