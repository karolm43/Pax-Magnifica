import { describe, expect, it } from "vitest";
import { ACTIVITY_FACT_TYPES } from "@/entities/data/activity.gen";
import { FACT_NEWS, isNewsFact } from "./activityNews";

describe("what the short Activity shows (T-0926)", () => {
  it("has one decision for every fact type of the generated vocabulary", () => {
    // Exhaustive by type in the type system; this catches a stale hand-written or generated list.
    expect(Object.keys(FACT_NEWS).sort()).toEqual([...ACTIVITY_FACT_TYPES].sort());
  });

  it("marks the table's news and keeps payments, resources and bookkeeping out", () => {
    for (const type of [
      "explore_card",
      "card_revealed",
      "relic_fragment",
      "attached",
      "action_card",
      "leader",
      "breakthrough_unlocked",
      "ability_used",
      "tech",
      "objective_scored",
      "law_enacted",
      "vp",
      "custodians_removed",
      "planet_lost",
      "planet_destroyed",
      "units",
      "action_card_taken",
      "queued_played",
    ] as const) {
      expect(isNewsFact(type), type).toBe(true);
    }
    for (const type of [
      "tg",
      "commodities",
      "cc",
      "tech_exhausted",
      "tech_readied",
      "reactions_passed",
      "deck_reshuffled",
      "setup_placement",
    ] as const) {
      expect(isNewsFact(type), type).toBe(false);
    }
  });
});
