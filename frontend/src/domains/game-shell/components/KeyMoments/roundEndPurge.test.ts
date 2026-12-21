import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityFact } from "@/api/useBoardEditor";
import { momentsForEntry } from "./keyMoments";
import { momentSceneKey } from "./KeyMomentStage";

/**
 * T-0516: Ahk-Syl Siven (Nomad) and Darktalon Treilla (Letnev) are purged at the end of the
 * round (T-0302). Both `leader`/`purged` facts land in ONE Activity entry (the `round:next`
 * entry - see `test_activity.test_heroes_are_purged_at_the_end_of_the_round_in_the_feed`), so
 * the detector must yield one hero moment per purged hero, in fact order - not just the first.
 */

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  delta: null,
  detail: null,
  ...f,
});

function entry(facts: ActivityFact[]): ActivityEntry {
  return {
    seq: 42,
    is_current: true,
    created_at: null,
    activity: {
      kind: "tactical",
      action: "round.start",
      actor_id: "p1",
      target_id: null,
      subject: null,
      detail: null,
      round: 2,
      phase: "strategy",
      facts,
    },
  };
}

const isHero = (id: string) => id === "nomadhero" || id === "letnevhero";

const heroMoments = (e: ActivityEntry) =>
  momentsForEntry(e, isHero).filter((m) => m.kind === "hero");

describe("round-end hero purges (T-0516)", () => {
  it("Nomad + Letnev purged in one entry -> two hero moments, in fact order", () => {
    // The real `round:next` fact shape (backend `derive_activity`, T-0302): both purge facts,
    // then each hero's `ability_used` note.
    const e = entry([
      fact({ type: "leader", player_id: "p1", value: "nomadhero", detail: "purged" }),
      fact({ type: "leader", player_id: "p2", value: "letnevhero", detail: "purged" }),
      fact({ type: "ability_used", player_id: "p2", value: "leaders:letnevhero" }),
      fact({ type: "ability_used", player_id: "p1", value: "leaders:nomadhero" }),
    ]);

    expect(heroMoments(e)).toEqual([
      { kind: "hero", seq: 42, player: "p1", leaderId: "nomadhero" },
      { kind: "hero", seq: 42, player: "p2", leaderId: "letnevhero" },
    ]);
  });

  it("reversed fact order -> moments follow the facts", () => {
    const e = entry([
      fact({ type: "leader", player_id: "p2", value: "letnevhero", detail: "purged" }),
      fact({ type: "leader", player_id: "p1", value: "nomadhero", detail: "purged" }),
    ]);

    expect(heroMoments(e).map((m) => (m.kind === "hero" ? m.leaderId : null))).toEqual([
      "letnevhero",
      "nomadhero",
    ]);
  });

  it("one hero purge + a later note of the same hero in the entry -> one moment", () => {
    const e = entry([
      fact({ type: "leader", player_id: "p1", value: "nomadhero", detail: "purged" }),
      fact({ type: "effect", player_id: "p1", value: "leaders:nomadhero", detail: "round" }),
      fact({ type: "ability_used", player_id: "p1", value: "leaders:nomadhero" }),
    ]);

    expect(heroMoments(e)).toEqual([
      { kind: "hero", seq: 42, player: "p1", leaderId: "nomadhero" },
    ]);
  });
});

describe("momentSceneKey (T-0516)", () => {
  const purged = entry([
    fact({ type: "leader", player_id: "p1", value: "nomadhero", detail: "purged" }),
    fact({ type: "leader", player_id: "p2", value: "letnevhero", detail: "purged" }),
  ]);

  it("two heroes purged in one entry (same seq, same kind) get distinct scene keys", () => {
    const [nomad, letnev] = heroMoments(purged);
    // The old `${seq}-${kind}` key was identical for both: React reused the first scene's DOM
    // node, so the second hero's scene never mounted fresh (animations did not restart).
    expect(momentSceneKey(nomad)).toBe("42-hero-p1-nomadhero");
    expect(momentSceneKey(letnev)).toBe("42-hero-p2-letnevhero");
    expect(momentSceneKey(nomad)).not.toBe(momentSceneKey(letnev));
  });

  it("the key is stable for the same moment and differs across entries", () => {
    const [nomad] = heroMoments(purged);
    expect(momentSceneKey(nomad)).toBe(momentSceneKey(nomad));
    expect(momentSceneKey({ ...nomad, seq: 43 })).not.toBe(momentSceneKey(nomad));
  });
});
