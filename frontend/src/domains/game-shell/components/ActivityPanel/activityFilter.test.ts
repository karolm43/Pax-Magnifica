import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityKind } from "@/api/useBoardEditor";
import { isImportantActivityEntry, matchesActivityFilter } from "./activityFilter";

/** A minimal feed entry of the given kind (`describeActivity` wording is irrelevant here). */
function entry(kind: ActivityKind): ActivityEntry {
  return {
    seq: 1,
    is_current: true,
    created_at: null,
    activity: {
      kind,
      action: "update",
      actor_id: null,
      target_id: null,
      subject: null,
      detail: null,
      round: 1,
      phase: "action",
      facts: [],
    },
  };
}

describe("matchesActivityFilter — the panel's visibility filter (T-0517)", () => {
  it("the default 'all' view hides God-Mode entries and shows everything else", () => {
    expect(matchesActivityFilter(entry("godmode"), "all")).toBe(false);
    expect(matchesActivityFilter(entry("turn"), "all")).toBe(true);
    expect(matchesActivityFilter(entry("tactical"), "all")).toBe(true);
    expect(matchesActivityFilter(entry("combat"), "all")).toBe(true);
  });

  it("each category chip shows only its own kinds", () => {
    expect(matchesActivityFilter(entry("combat"), "combat")).toBe(true);
    expect(matchesActivityFilter(entry("tactical"), "combat")).toBe(false);
    expect(matchesActivityFilter(entry("tactical"), "moves")).toBe(true);
    expect(matchesActivityFilter(entry("exploration"), "moves")).toBe(true);
    expect(matchesActivityFilter(entry("strategy"), "moves")).toBe(false);
    expect(matchesActivityFilter(entry("scoring"), "progress")).toBe(true);
    expect(matchesActivityFilter(entry("misc"), "progress")).toBe(true);
    expect(matchesActivityFilter(entry("turn"), "flow")).toBe(true);
    expect(matchesActivityFilter(entry("economy"), "economy")).toBe(true);
  });

  it("the 'admin' chip is the only view that shows God-Mode entries", () => {
    expect(matchesActivityFilter(entry("godmode"), "admin")).toBe(true);
    expect(matchesActivityFilter(entry("turn"), "admin")).toBe(false);
  });
});

describe("isImportantActivityEntry — reaction-window short list (T-0886)", () => {
  const withAction = (action: string, kind: ActivityKind = "turn"): ActivityEntry => ({
    ...entry(kind),
    activity: { ...entry(kind).activity, action: action as ActivityEntry["activity"]["action"] },
  });

  it("keeps ordinary events, drops passes and technical window entries", () => {
    expect(isImportantActivityEntry(withAction("round.start"))).toBe(true);
    expect(isImportantActivityEntry(withAction("combat.start", "combat"))).toBe(true);
    expect(isImportantActivityEntry(withAction("reactions.passed"))).toBe(false);
    expect(isImportantActivityEntry(withAction("reactions.wait"))).toBe(false);
    expect(isImportantActivityEntry(withAction("reactions.quick"))).toBe(false);
    expect(isImportantActivityEntry(withAction("reactions.window"))).toBe(false);
    expect(isImportantActivityEntry(withAction("turn.pass"))).toBe(false);
    expect(isImportantActivityEntry(entry("godmode"))).toBe(false);
  });

  it("a pass entry carrying a queued_played fact stays (the play survives stripping)", () => {
    const queued: ActivityEntry = {
      ...withAction("reactions.passed"),
      activity: {
        ...entry("turn").activity,
        action: "reactions.passed" as ActivityEntry["activity"]["action"],
        facts: [
          { type: "reactions_passed", player_id: "p1", detail: "label" },
          { type: "queued_played", player_id: "p2", detail: "action_card", value: "dh1" },
        ] as ActivityEntry["activity"]["facts"],
      },
    };
    expect(isImportantActivityEntry(queued)).toBe(true);
    const purePass: ActivityEntry = {
      ...queued,
      activity: {
        ...queued.activity,
        facts: [
          { type: "reactions_passed", player_id: "p1", detail: "label" },
        ] as ActivityEntry["activity"]["facts"],
      },
    };
    expect(isImportantActivityEntry(purePass)).toBe(false);
  });

  it("a real event carrying grouped pass facts stays important (facts stripped at render)", () => {
    const grouped: ActivityEntry = {
      ...withAction("update"),
      activity: {
        ...entry("turn").activity,
        action: "agenda.reveal" as ActivityEntry["activity"]["action"],
        facts: [{ type: "reactions_passed", player_id: "p1", detail: "label" }] as ActivityEntry["activity"]["facts"],
      },
    };
    expect(isImportantActivityEntry(grouped)).toBe(true);
  });
});
