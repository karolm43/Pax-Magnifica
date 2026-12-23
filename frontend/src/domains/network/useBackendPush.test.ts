import { createElement, type ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { renderHook } from "@testing-library/react";
import { QueryClient, QueryClientProvider, type Query } from "@tanstack/react-query";
import {
  clearAllTableSeatTokens,
  clearSeatToken,
  setCurrentTableId,
  storeSeatToken,
} from "@/api/actorIdentity";
import { noteLocalRefresh } from "@/api/pushStatus";
import { usePresenceStore } from "@/domains/presence/presenceStore";
import { isDynamicGameQuery, useBackendPush } from "./useBackendPush";

class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onclose: ((event: CloseEvent) => void) | null = null;
  constructor(public readonly url: string) {
    FakeWebSocket.instances.push(this);
  }
  close() {}
}

describe("useBackendPush", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    FakeWebSocket.instances = [];
    vi.stubGlobal("WebSocket", FakeWebSocket);
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    window.history.replaceState(window.history.state, "", "/");
    sessionStorage.clear();
    clearAllTableSeatTokens();
    setCurrentTableId(null);
    clearSeatToken();
  });

  const renderPush = () => {
    const client = new QueryClient();
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);
    const rendered = renderHook(() => useBackendPush(true), { wrapper });
    return { client, ...rendered };
  };

  const closeSocket = (index: number, code: number) => {
    FakeWebSocket.instances[index].onclose?.({ code } as CloseEvent);
  };

  it("skips static catalog queries and keeps dynamic game queries", () => {
    const queryFor = (key: unknown[]) => ({ queryKey: key }) as unknown as Query;
    expect(isDynamicGameQuery(queryFor(["playerData", "demo"]))).toBe(true);
    expect(isDynamicGameQuery(queryFor(["strategyCards"]))).toBe(true);
    expect(isDynamicGameQuery(queryFor(["factionBriefing", "sol"]))).toBe(false);
    expect(isDynamicGameQuery(queryFor(["factions"]))).toBe(false);
    expect(isDynamicGameQuery(queryFor(["engineConfig"]))).toBe(false);
    expect(isDynamicGameQuery(queryFor(["variantData", "demo", "v1"]))).toBe(false);
    expect(isDynamicGameQuery(queryFor(["rules", "index"]))).toBe(false);
  });

  it("skips redundant invalidation when local refresh already ran for the burst", () => {
    const client = new QueryClient();
    const invalidateSpy = vi.spyOn(client, "invalidateQueries");
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);

    renderHook(() => useBackendPush(true), { wrapper });
    const socket = FakeWebSocket.instances[0];
    expect(socket).toBeDefined();

    // Message arrives from our own mutation, followed immediately by local refresh().
    socket.onmessage?.({ data: '{"type":"changed","seq":5}' } as MessageEvent);
    vi.advanceTimersByTime(5);
    noteLocalRefresh();
    vi.advanceTimersByTime(25);
    expect(invalidateSpy).not.toHaveBeenCalled();

    // A later message (e.g. bot move) after local refresh is NOT skipped.
    vi.advanceTimersByTime(5);
    socket.onmessage?.({ data: '{"type":"changed","seq":6}' } as MessageEvent);
    vi.advanceTimersByTime(25);
    expect(invalidateSpy).toHaveBeenCalledTimes(1);
    expect(invalidateSpy).toHaveBeenCalledWith(
      expect.objectContaining({ refetchType: "active", predicate: isDynamicGameQuery }),
    );
  });

  it("keeps presence away from the queries and forgets every hand when the socket drops", () => {
    const client = new QueryClient();
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);
    const { unmount } = renderHook(() => useBackendPush(true), { wrapper });
    const socket = FakeWebSocket.instances[0];
    socket.onopen?.();
    expect(usePresenceStore.getState().socket).toBe(socket);
    const invalidateSpy = vi.spyOn(client, "invalidateQueries");

    const pointer = { tile: "000", x: 1, y: 2 };
    socket.onmessage?.({
      data: JSON.stringify({ type: "presence", player: "p2", pointer, held: [] }),
    } as MessageEvent);
    vi.advanceTimersByTime(1000);
    expect(usePresenceStore.getState().hands.p2.pointer).toEqual(pointer);
    expect(invalidateSpy).not.toHaveBeenCalled();

    socket.onclose?.({ code: 1006 } as CloseEvent);
    expect(usePresenceStore.getState()).toEqual({ hands: {}, socket: null });
    vi.advanceTimersByTime(2000);
    FakeWebSocket.instances[1].onopen?.();
    expect(usePresenceStore.getState().socket).toBe(FakeWebSocket.instances[1]);
    unmount();
    expect(usePresenceStore.getState().socket).toBeNull();
  });

  it("retries a transient close after 2 s, not before", () => {
    renderPush();
    closeSocket(0, 1006);
    vi.advanceTimersByTime(1999);
    expect(FakeWebSocket.instances).toHaveLength(1);
    vi.advanceTimersByTime(1);
    expect(FakeWebSocket.instances).toHaveLength(2);
  });

  it("backs off exponentially (capped) on 4401 and never retries every 2 s", () => {
    renderPush();
    // 10 s -> 20 s -> 40 s -> 60 s (cap) -> 60 s ...
    closeSocket(0, 4401);
    vi.advanceTimersByTime(2000);
    expect(FakeWebSocket.instances).toHaveLength(1);
    vi.advanceTimersByTime(8000);
    expect(FakeWebSocket.instances).toHaveLength(2);

    closeSocket(1, 4401);
    vi.advanceTimersByTime(10_000);
    expect(FakeWebSocket.instances).toHaveLength(2);
    vi.advanceTimersByTime(10_000);
    expect(FakeWebSocket.instances).toHaveLength(3);

    closeSocket(2, 4401);
    vi.advanceTimersByTime(39_999);
    expect(FakeWebSocket.instances).toHaveLength(3);
    vi.advanceTimersByTime(1);
    expect(FakeWebSocket.instances).toHaveLength(4);

    closeSocket(3, 4401);
    vi.advanceTimersByTime(59_999);
    expect(FakeWebSocket.instances).toHaveLength(4);
    vi.advanceTimersByTime(1);
    expect(FakeWebSocket.instances).toHaveLength(5);

    closeSocket(4, 4401);
    vi.advanceTimersByTime(59_999);
    expect(FakeWebSocket.instances).toHaveLength(5);
    vi.advanceTimersByTime(1);
    expect(FakeWebSocket.instances).toHaveLength(6);
  });

  it("resets the 4401 backoff on a successful open (and still resyncs on open)", () => {
    const { client } = renderPush();
    const invalidateSpy = vi.spyOn(client, "invalidateQueries");

    closeSocket(0, 4401);
    vi.advanceTimersByTime(10_000);
    expect(FakeWebSocket.instances).toHaveLength(2);
    // Second consecutive 4401 would wait 20 s if the backoff were not reset.
    closeSocket(1, 4401);
    vi.advanceTimersByTime(19_999);
    expect(FakeWebSocket.instances).toHaveLength(2);
    vi.advanceTimersByTime(1);
    expect(FakeWebSocket.instances).toHaveLength(3);

    FakeWebSocket.instances[2].onopen?.();
    expect(invalidateSpy).toHaveBeenCalledWith(
      expect.objectContaining({ refetchType: "active" }),
    );

    closeSocket(2, 4401);
    vi.advanceTimersByTime(9999);
    expect(FakeWebSocket.instances).toHaveLength(3);
    vi.advanceTimersByTime(1);
    expect(FakeWebSocket.instances).toHaveLength(4);
  });

  it("unmount cancels a pending backed-off retry", () => {
    const { unmount } = renderPush();
    closeSocket(0, 4401);
    unmount();
    vi.advanceTimersByTime(180_000);
    expect(FakeWebSocket.instances).toHaveLength(1);
  });

  it("reconnects at once when the current table changes while mounted", () => {
    renderPush();
    expect(FakeWebSocket.instances).toHaveLength(1);
    expect(FakeWebSocket.instances[0].url).not.toContain("table=");

    setCurrentTableId("tbl1");
    expect(FakeWebSocket.instances).toHaveLength(2);
    expect(FakeWebSocket.instances[1].url).toContain("table=tbl1");

    setCurrentTableId("tbl2");
    expect(FakeWebSocket.instances).toHaveLength(3);
    expect(FakeWebSocket.instances[2].url).toContain("table=tbl2");

    setCurrentTableId(null);
    expect(FakeWebSocket.instances).toHaveLength(4);
    expect(FakeWebSocket.instances[3].url).not.toContain("table=");
  });

  it("reconnects at once when the current seat token changes while mounted", () => {
    renderPush();
    expect(FakeWebSocket.instances[0].url).not.toContain("token=");

    storeSeatToken("fresh-token");
    expect(FakeWebSocket.instances).toHaveLength(2);
    expect(FakeWebSocket.instances[1].url).toContain("token=fresh-token");

    // Storing a token for a non-current table must not churn the socket.
    storeSeatToken("other-token", "tbl-other");
    expect(FakeWebSocket.instances).toHaveLength(2);
  });

  it("4404 (unknown/closed table) backs off slowly like 4401 but never stops", () => {
    setCurrentTableId("gone-table");
    renderPush();
    expect(FakeWebSocket.instances).toHaveLength(1);
    expect(FakeWebSocket.instances[0].url).toContain("table=gone-table");

    // 10 s, then 20 s: a table that comes back after a backend restart recovers
    // on its own, no reload (and no table change) needed.
    closeSocket(0, 4404);
    vi.advanceTimersByTime(2000);
    expect(FakeWebSocket.instances).toHaveLength(1);
    vi.advanceTimersByTime(8000);
    expect(FakeWebSocket.instances).toHaveLength(2);

    closeSocket(1, 4404);
    vi.advanceTimersByTime(19_999);
    expect(FakeWebSocket.instances).toHaveLength(2);
    vi.advanceTimersByTime(1);
    expect(FakeWebSocket.instances).toHaveLength(3);

    // A table change still reconnects at once, ahead of any backoff timer.
    setCurrentTableId("live-table");
    expect(FakeWebSocket.instances).toHaveLength(4);
    expect(FakeWebSocket.instances[3].url).toContain("table=live-table");
  });
});
