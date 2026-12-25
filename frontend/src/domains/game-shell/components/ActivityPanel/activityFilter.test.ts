import { describe, expect, it } from "vitest";
import type { ActivityEntry, ActivityKind } from "@/api/useBoardEditor";
import { matchesActivityFilter } from "./activityFilter";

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
