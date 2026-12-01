import { createElement, type ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { renderHook } from "@testing-library/react";
import { QueryClient, QueryClientProvider, type Query } from "@tanstack/react-query";
import { noteLocalRefresh } from "@/api/pushStatus";
import { isDynamicGameQuery, useBackendPush } from "./useBackendPush";

class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onclose: (() => void) | null = null;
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
  });

  it("skips static catalog queries and keeps dynamic game queries", () => {
    const queryFor = (key: unknown[]) => ({ queryKey: key }) as unknown as Query;
    expect(isDynamicGameQuery(queryFor(["playerData", "demo"]))).toBe(true);
    expect(isDynamicGameQuery(queryFor(["strategyCards"]))).toBe(true);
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
});
