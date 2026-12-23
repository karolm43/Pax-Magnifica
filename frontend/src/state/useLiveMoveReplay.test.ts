/*
 * T-0881: `arriving` is true from the feed request that may bring a flight until the ships land,
 * and it always ends, so the end-of-turn card that waits for it always opens.
 */
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameData } from "@/entities/game/types";

const m = vi.hoisted(() => ({ feed: undefined as object | undefined, isFetching: false }));
vi.mock("@/api/boardQueries", async (original) => ({
  ...(await original<typeof import("@/api/boardQueries")>()),
  useActivityFeed: () => ({ data: m.feed, isFetching: m.isFetching }),
}));

const { useLiveMoveReplay } = await import("./useLiveMoveReplay");

const board = (at: string) =>
  ({
    tiles: Object.fromEntries(["101", "202"].map((position) => [position, {
      properties: { x: 0, y: 0 },
      entityPlacements: position === at ? [{ entityType: "unit", entityId: "ca", faction: "sol", count: 1, x: 0, y: 0 }] : [],
    }])),
  }) as unknown as GameData;
const before = board("202");
const after = board("101");

const step = { seq: 1, activity: { action: "tactical.activate", actor_id: "p1", facts: [] } };
const move = {
  seq: 2,
  activity: {
    action: "tactical.move", actor_id: "p1", subject: "202",
    facts: [{ type: "move_route", player_id: "p1", route: ["202", "101"], hops: ["lane"], anomalies: {} }],
  },
};
const feed = (...entries: object[]) => ({
  entries, current_seq: null, players: { p1: { faction: "sol", color: "blue", display_name: "P1", is_bot: false } },
});

/** The page is open and quiet, then a push refetches the feed. */
function open({ enabled = true } = {}) {
  m.feed = feed(step);
  const hook = renderHook((p: { live: GameData; enabled: boolean }) => useLiveMoveReplay(p.live, p.enabled), {
    initialProps: { live: before, enabled },
  });
  const set = (next: Partial<typeof m>, live = before) => {
    Object.assign(m, next);
    hook.rerender({ live, enabled });
  };
  return { ...hook, set, arriving: () => hook.result.current.arriving };
}

beforeEach(() => {
  vi.useFakeTimers();
  Object.assign(m, { feed: undefined, isFetching: false });
});
afterEach(() => vi.useRealTimers());

describe("arriving (T-0881)", () => {
  it("holds from the request, through the pairing with the map, until the ships land", () => {
    const { set, arriving, result } = open();
    expect(arriving()).toBe(false);
    set({ isFetching: true });
    expect(arriving()).toBe(true);
    set({ isFetching: false, feed: feed(step, move) });
    expect(result.current.replay).toBeUndefined();
    expect(arriving()).toBe(true);
    set({}, after);
    expect(result.current.replay?.active).toBe(true);
    expect(arriving()).toBe(true);
    act(() => result.current.stop());
    expect(arriving()).toBe(false);
  });

  it("ends with the answer when nothing flew", () => {
    const { set, arriving } = open();
    set({ isFetching: true });
    set({ isFetching: false, feed: feed(step, { ...step, seq: 2 }) });
    expect(arriving()).toBe(false);
  });

  it("a reload does not replay, so it does not hold", () => {
    m.feed = feed(step, move);
    const { result } = renderHook(() => useLiveMoveReplay(after, true));
    expect(result.current.arriving).toBe(false);
  });

  it("gives up a request that hangs, and a move whose map never comes", () => {
    const { set, arriving } = open();
    set({ isFetching: true });
    act(() => void vi.advanceTimersByTime(4000));
    expect(arriving()).toBe(false);
    set({ isFetching: false, feed: feed(step, move) });
    expect(arriving()).toBe(true);
    act(() => void vi.advanceTimersByTime(4000));
    expect(arriving()).toBe(false);
  });

  it("never holds where flights do not play", () => {
    const { set, arriving } = open({ enabled: false });
    set({ isFetching: true });
    expect(arriving()).toBe(false);
    set({ isFetching: false, feed: feed(step, move) });
    expect(arriving()).toBe(false);
  });
});
