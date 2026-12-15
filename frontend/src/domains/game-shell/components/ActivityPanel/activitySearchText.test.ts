import { describe, expect, it } from "vitest";
import type { ActivityEntry } from "@/api/useBoardEditor";
import type { ActivityContext } from "./describeActivity";
import { activitySearchText } from "./activitySearchText";

const ctx: ActivityContext = {
  players: {
    p1: {
      faction: "sol",
      color: "blue",
      display_name: "Ala",
      faction_name: "Federation of Sol",
      is_bot: false,
    },
    p2: {
      faction: "nekro",
      color: "red",
      display_name: "Bob",
      faction_name: "Nekro Virus",
      is_bot: false,
    },
  },
  systemName: (pos) => (pos === "105" ? "Mecatol Rex" : pos),
  systemHint: () => "",
};

function entry(activity: Partial<ActivityEntry["activity"]>): ActivityEntry {
  return {
    seq: 1,
    is_current: true,
    created_at: null,
    activity: {
      kind: "tactical",
      action: "tactical.activate",
      actor_id: "p1",
      target_id: null,
      subject: null,
      detail: null,
      round: 1,
      phase: "ACTION",
      turn_player: "p1",
      step: null,
      facts: [],
      ...activity,
    },
  };
}

describe("activitySearchText", () => {
  it("includes actor, target and turn-player display names plus subject and detail", () => {
    const text = activitySearchText(
      entry({
        actor_id: "p1",
        target_id: "p2",
        turn_player: "p1",
        subject: "105",
        detail: "gd",
      }),
      ctx,
    );
    expect(text).toContain("federation of sol");
    expect(text).toContain("nekro virus");
    expect(text).toContain("mecatol rex");
  });

  it("resolves fact values, details and planets through the static lookups", () => {
    const text = activitySearchText(
      entry({
        facts: [
          { type: "tech", player_id: "p1", value: "gd", delta: null, detail: null },
          { type: "planet_gained", player_id: "p1", value: "jord", delta: null, detail: null },
          { type: "planet_exhausted", player_id: "p2", value: null, delta: null, detail: null, planet: "mr" },
        ],
      }),
      ctx,
    );
    expect(text).toContain("gravity drive");
    expect(text).toContain("jord");
    expect(text).toContain("mecatol rex");
    expect(text).toContain("nekro virus");
  });

  it("resolves a strategy card value and is lower-cased for matching", () => {
    const text = activitySearchText(
      entry({
        action: "strategy.pick",
        subject: "1",
        facts: [{ type: "strategy_card_gained", player_id: "p1", value: "1", delta: null, detail: null }],
      }),
      ctx,
    );
    expect(text).toContain("leadership");
    expect(text).toBe(text.toLowerCase());
  });

  it("resolves unit async ids to their unit names", () => {
    const text = activitySearchText(
      entry({
        facts: [{ type: "units", player_id: "p1", value: "cv", delta: 1, detail: null }],
      }),
      ctx,
    );
    expect(text).toContain("carrier");
  });

  it("includes a player's display_name when no faction name is known", () => {
    const guestCtx: ActivityContext = {
      ...ctx,
      players: {
        ...ctx.players,
        p3: { faction: null, color: null, display_name: "Carol", is_bot: false },
      },
    };
    const text = activitySearchText(
      entry({ actor_id: "p3", turn_player: "p3" }),
      guestCtx,
    );
    expect(text).toContain("carol");
  });

  it("never includes unresolved ids as literal 'undefined' or 'null'", () => {
    const text = activitySearchText(
      entry({
        actor_id: null,
        turn_player: null,
        facts: [{ type: "vp", player_id: null, value: null, delta: 1, detail: null }],
      }),
      ctx,
    );
    expect(text).not.toContain("undefined");
    expect(text).not.toContain("null");
  });
});
