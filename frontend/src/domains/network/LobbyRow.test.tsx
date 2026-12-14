/*
 * `movedAgo` boundaries (T-0519): the minute/hour/day thresholds in
 * `LobbyRow.tsx`, queried as pure values against a fixed `nowMs` so the
 * boundaries are exact rather than racing the wall clock.
 */
import { describe, expect, it } from "vitest";
import { movedAgo } from "./LobbyRow";

const NOW = Date.parse("2026-12-14T12:00:00Z");
const ago = (ms: number) => new Date(NOW - ms).toISOString();
const MIN = 60_000;
const HOUR = 60 * MIN;

describe("movedAgo", () => {
  it("reads null for unknown or unparseable timestamps", () => {
    expect(movedAgo(null, NOW)).toBeNull();
    expect(movedAgo(undefined, NOW)).toBeNull();
    expect(movedAgo("", NOW)).toBeNull();
    expect(movedAgo("not-a-date", NOW)).toBeNull();
  });

  it("reads 'moved just now' under a minute, including a future timestamp", () => {
    expect(movedAgo(ago(0), NOW)).toBe("moved just now");
    expect(movedAgo(ago(59_999), NOW)).toBe("moved just now");
    expect(movedAgo(new Date(NOW + 5 * MIN).toISOString(), NOW)).toBe("moved just now");
  });

  it("switches to minutes at exactly one minute and floors within the hour", () => {
    expect(movedAgo(ago(MIN), NOW)).toBe("moved 1 min ago");
    expect(movedAgo(ago(59 * MIN), NOW)).toBe("moved 59 min ago");
    expect(movedAgo(ago(59 * MIN + 59_999), NOW)).toBe("moved 59 min ago");
  });

  it("switches to hours at exactly one hour and floors within the day", () => {
    expect(movedAgo(ago(HOUR), NOW)).toBe("moved 1 h ago");
    expect(movedAgo(ago(23 * HOUR), NOW)).toBe("moved 23 h ago");
    expect(movedAgo(ago(23 * HOUR + 59 * MIN), NOW)).toBe("moved 23 h ago");
  });

  it("switches to days at exactly 24 hours and floors whole days", () => {
    expect(movedAgo(ago(24 * HOUR), NOW)).toBe("moved 1 d ago");
    expect(movedAgo(ago(47 * HOUR), NOW)).toBe("moved 1 d ago");
    expect(movedAgo(ago(48 * HOUR), NOW)).toBe("moved 2 d ago");
    expect(movedAgo(ago(30 * 24 * HOUR), NOW)).toBe("moved 30 d ago");
  });
});
