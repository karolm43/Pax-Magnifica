import { describe, expect, it } from "vitest";
import type { Activity, ActivityEntry } from "@/api/useBoardEditor";
import { activityDigest, isSinceOwnAction } from "./activityDigest";

function activity(actor_id: string | null, kind: Activity["kind"] = "tactical"): Activity {
  return {
    kind,
    actor_id,
    action: "update",
    target_id: null,
    subject: null,
    detail: null,
    round: 1,
    phase: "action",
    facts: [],
  };
}

function entry(
  seq: number,
  actor_id: string | null,
  kind: Activity["kind"] = "tactical",
): ActivityEntry {
  return {
    seq,
    is_current: false,
    created_at: null,
    activity: activity(actor_id, kind),
  };
}

const feed = (entries: ActivityEntry[], current_seq: number | null = null) => ({
  entries,
  current_seq,
});

describe("activityDigest", () => {
  it("has no window without a viewer seat", () => {
    expect(activityDigest(feed([entry(1, "p1")]), null)).toBeNull();
  });

  it("has no window before the viewer acted once", () => {
    expect(activityDigest(feed([entry(1, "p2"), entry(2, "p3")]), "p1")).toBeNull();
  });

  it("keeps only what happened after the viewer's own last entry", () => {
    const digest = activityDigest(
      feed([entry(1, "p2"), entry(2, "p1"), entry(3, "p2"), entry(4, "p3")]),
      "p1",
    );

    expect(digest?.lastOwnSeq).toBe(2);
    expect(digest?.entries.map((e) => e.seq)).toEqual([3, 4]);
    expect(digest?.actors).toEqual(["p2", "p3"]);
  });

  it("counts the viewer once as an actor of the window, but does not list them", () => {
    const digest = activityDigest(
      feed([entry(1, "p1"), entry(2, "p2"), entry(3, "p1")]),
      "p1",
    );

    // The viewer's own later entry moves the mark forward.
    expect(digest?.lastOwnSeq).toBe(3);
    expect(digest?.entries).toEqual([]);
    expect(digest?.actors).toEqual([]);
  });

  it("ignores undone entries past the current snapshot", () => {
    const digest = activityDigest(
      feed([entry(1, "p1"), entry(2, "p2"), entry(3, "p3")], 2),
      "p1",
    );

    expect(digest?.entries.map((e) => e.seq)).toEqual([2]);
    expect(digest?.actors).toEqual(["p2"]);
  });

  it("never counts God-Mode rows as news", () => {
    const digest = activityDigest(
      feed([entry(1, "p1"), entry(2, "p2"), entry(3, "p2", "godmode")]),
      "p1",
    );

    expect(digest?.entries.map((e) => e.seq)).toEqual([2]);
  });
});

describe("isSinceOwnAction", () => {
  const digest = { lastOwnSeq: 2, entries: [], actors: [] };

  it("marks rows newer than the mark and inside the current snapshot", () => {
    expect(isSinceOwnAction(entry(3, "p2"), digest, 3)).toBe(true);
    expect(isSinceOwnAction(entry(2, "p1"), digest, 3)).toBe(false);
    expect(isSinceOwnAction(entry(4, "p2"), digest, 3)).toBe(false);
  });

  it("marks nothing without a window", () => {
    expect(isSinceOwnAction(entry(3, "p2"), null, null)).toBe(false);
  });
});
