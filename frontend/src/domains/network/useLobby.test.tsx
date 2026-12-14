/*
 * The watch action's identity guard (T-0512): a seated player opening a
 * `?watch=1` link keeps their seat token; only a spectator token is resent.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearSeatToken, getSeatToken, storeSeatToken } from "@/api/actorIdentity";
import { useLobbyActions } from "./useLobby";

const meBody = (over: Record<string, unknown>) =>
  JSON.stringify({
    network: true,
    authenticated: true,
    player_id: null,
    host: false,
    member_id: null,
    name: null,
    spectator: false,
    ...over,
  });

/** Fetch stub: `/network/me` answers `me` (or fails with `meStatus`), `/lobby/watch` a fresh watcher. */
function stubFetch(me: string, meStatus = 200) {
  const calls: { path: string; body: unknown }[] = [];
  const fetchMock = (path: string, init?: { body?: string }): Promise<Response> => {
    const url = String(path);
    const body = init?.body ? (JSON.parse(init.body) as unknown) : undefined;
    calls.push({ path: url, body });
    if (url.includes("/network/me")) {
      return Promise.resolve(new Response(meStatus === 200 ? me : "boom", { status: meStatus }));
    }
    if (url.includes("/lobby/watch")) {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            member_id: "s1",
            name: "Watcher",
            token: "fresh-watch-token",
            spectator: true,
          }),
          { status: 200 },
        ),
      );
    }
    return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
  };
  vi.stubGlobal("fetch", vi.fn(fetchMock));
  return calls;
}

function renderActions() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return renderHook(() => useLobbyActions(), { wrapper });
}

describe("useLobbyActions.watch identity guard (T-0512)", () => {
  beforeEach(() => {
    clearSeatToken();
    sessionStorage.clear();
  });
  afterEach(() => vi.unstubAllGlobals());

  it("a seated player opening a watch link keeps their seat token", async () => {
    storeSeatToken("my-seat-token");
    const calls = stubFetch(meBody({ player_id: "p2", member_id: "m9" }));
    const { result } = renderActions();

    await expect(result.current.watch("Watcher")).rejects.toThrow(/already seated/);

    expect(getSeatToken()).toBe("my-seat-token");
    expect(sessionStorage.getItem("custodian.token")).toBe("my-seat-token");
    expect(calls.some((c) => c.path.includes("/lobby/watch"))).toBe(false);
  });

  it("an existing spectator resends their token and keeps the returned slot", async () => {
    storeSeatToken("my-watch-token");
    const calls = stubFetch(meBody({ spectator: true, member_id: "s1" }));
    const { result } = renderActions();

    let watcher: Awaited<ReturnType<typeof result.current.watch>> | undefined;
    await act(async () => {
      watcher = await result.current.watch("Watcher");
    });

    expect(watcher?.token).toBe("fresh-watch-token");
    expect(getSeatToken()).toBe("fresh-watch-token");
    const watchCall = calls.find((c) => c.path.includes("/lobby/watch"));
    expect(watchCall?.body).toEqual({ name: "Watcher", token: "my-watch-token" });
  });

  it("a failed identity lookup aborts the watch and keeps the seat token (T-0512 attempt 2)", async () => {
    storeSeatToken("my-seat-token");
    const calls = stubFetch("boom", 500);
    const { result } = renderActions();

    await expect(result.current.watch("Watcher")).rejects.toThrow();
    expect(getSeatToken()).toBe("my-seat-token");
    expect(sessionStorage.getItem("custodian.token")).toBe("my-seat-token");
    expect(calls.some((c) => c.path.includes("/lobby/watch"))).toBe(false);
  });

  it("an explicitly unknown token (authenticated:false) may watch fresh", async () => {
    storeSeatToken("stale-token");
    const calls = stubFetch(meBody({ authenticated: false }));
    const { result } = renderActions();

    let watcher: Awaited<ReturnType<typeof result.current.watch>> | undefined;
    await act(async () => {
      watcher = await result.current.watch("Watcher");
    });

    expect(watcher?.token).toBe("fresh-watch-token");
    expect(getSeatToken()).toBe("fresh-watch-token");
    expect(calls.find((c) => c.path.includes("/lobby/watch"))?.body).toEqual({ name: "Watcher" });
  });

  it("with no token held, watching mints and stores a spectator token", async () => {
    const calls = stubFetch(meBody({}));
    const { result } = renderActions();

    let watcher: Awaited<ReturnType<typeof result.current.watch>> | undefined;
    await act(async () => {
      watcher = await result.current.watch("Watcher");
    });

    expect(watcher?.spectator).toBe(true);
    expect(getSeatToken()).toBe("fresh-watch-token");
    // No identity lookup needed when the tab holds no token at all.
    expect(calls.some((c) => c.path.includes("/network/me"))).toBe(false);
    expect(calls.find((c) => c.path.includes("/lobby/watch"))?.body).toEqual({ name: "Watcher" });
  });
});
