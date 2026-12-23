/*
 * Tables + lobby-hub hooks (T-0836) against the `src/api/routers/tables.py` shapes:
 * the table id travels URL-encoded in the path; joining stores the seat token
 * per table and makes the table current (`?table=` in the URL); leaving/deleting
 * forgets only that table's token; backend errors (401/403/404/422) reach the
 * caller as `FetchJsonError` with `.status` intact.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { createElement } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  clearAllTableSeatTokens,
  clearSeatToken,
  getCurrentTableId,
  getSeatToken,
  setCurrentTableId,
  storeSeatToken,
  subscribeIdentityChange,
} from "@/api/actorIdentity";
import { FetchJsonError } from "@/api/fetchJson";
import { ACCOUNT_ME_KEY, useAccountMe, useLogin, useLogout } from "./accountApi";
import {
  HUB_CHAT_LIMIT,
  LOBBY_CHAT_KEY,
  TABLES_KEY,
  mergeHubChatMessages,
  useCreateTable,
  useDeleteTable,
  useInviteToTable,
  useJoinTable,
  useLeaveTable,
  useLobbyChat,
  useOnlineAccounts,
  useSendLobbyChat,
  useTables,
  type HubChatMessage,
} from "./tablesApi";

const table = {
  table_id: "tbl1",
  name: "Alice's table",
  visibility: "public",
  state: "waiting",
  closing: false,
  creator_account_id: 3,
  host_account_id: 3,
  created_at: 42,
  save_name: null,
  invited_account_ids: [],
  members: [{ member_id: "m1", name: "Alice", account_id: 3, player_id: null }],
};

const joined = {
  table_id: "tbl1",
  account_id: 3,
  member_id: "m1",
  name: "Alice",
  token: "seat-tok-1",
  player_id: null,
  spectator: false,
  host: true,
};

type RecordedCall = { path: string; init?: RequestInit };

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function stubFetch(handler: (path: string, init?: RequestInit) => Response) {
  const calls: RecordedCall[] = [];
  const fetchMock = (path: string, init?: RequestInit): Promise<Response> => {
    calls.push({ path, init });
    return Promise.resolve(handler(path, init));
  };
  vi.stubGlobal("fetch", vi.fn(fetchMock));
  return calls;
}

function bodyOf(call: RecordedCall): unknown {
  return call.init?.body ? (JSON.parse(call.init.body as string) as unknown) : undefined;
}

function renderWithClient<T>(hook: () => T) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) =>
    createElement(QueryClientProvider, { client }, children);
  return { client, ...renderHook(hook, { wrapper }) };
}

function resetIdentityState() {
  window.history.replaceState(window.history.state, "", "/");
  sessionStorage.clear();
  clearAllTableSeatTokens();
  setCurrentTableId(null);
  clearSeatToken();
}

/** A few real scoped roots (previous table/account) + one static root. */
const SCOPED_KEYS: readonly unknown[][] = [
  ["playerData", "local"],
  ["history", "activity"],
  ["battle"],
  ["chat", "p1"],
  ["network", "me"],
];
function seedScopedCaches(client: QueryClient) {
  for (const key of SCOPED_KEYS) client.setQueryData(key, { stale: true });
  client.setQueryData(["factions"], [{ id: "sol" }]);
  client.setQueryData(["account", "me"], { id: 3, nick: "Alice", admin: false, blocked: false });
}
function expectScopedDropped(client: QueryClient) {
  for (const key of SCOPED_KEYS) {
    expect(client.getQueryData(key), JSON.stringify(key)).toBeUndefined();
  }
  expect(client.getQueryData(["factions"])).toEqual([{ id: "sol" }]);
  // The account itself did not change on a table switch: me stays cached, valid.
  expect(client.getQueryData(["account", "me"])).toEqual({
    id: 3,
    nick: "Alice",
    admin: false,
    blocked: false,
  });
}

beforeEach(resetIdentityState);
afterEach(() => {
  vi.unstubAllGlobals();
  resetIdentityState();
});

describe("useTables / useCreateTable", () => {
  it("useTables reads GET /tables", async () => {
    const calls = stubFetch(() => jsonResponse(200, [table]));
    const { result } = renderWithClient(() => useTables());
    await waitFor(() => expect(result.current.data).toEqual([table]));
    expect(calls[0].path).toBe("/bot/tables");
    expect(calls[0].init?.credentials).toBe("include");
  });

  it("useCreateTable posts name+visibility and a 422 cap answer reaches the caller", async () => {
    const calls = stubFetch((_path, init) =>
      init?.method === "POST"
        ? jsonResponse(422, { detail: "You already host 3 open tables; delete or finish one." })
        : jsonResponse(200, [table]),
    );
    const { result } = renderWithClient(() => useCreateTable());
    await expect(
      result.current.mutateAsync({ name: "Second", visibility: "private" }),
    ).rejects.toMatchObject({ status: 422 });
    expect(calls[0].path).toBe("/bot/tables");
    expect(bodyOf(calls[0])).toEqual({ name: "Second", visibility: "private" });
    await waitFor(() => expect(result.current.error).toBeInstanceOf(FetchJsonError));
  });

  it("useCreateTable success invalidates the tables list", async () => {
    stubFetch(() => jsonResponse(201, table));
    const { client, result } = renderWithClient(() => useCreateTable());
    client.setQueryData(TABLES_KEY, []);
    await expect(result.current.mutateAsync({})).resolves.toEqual(table);
    expect(client.getQueryState(TABLES_KEY)?.isInvalidated).toBe(true);
  });
});

describe("useJoinTable", () => {
  it("stores the seat token per table, makes the table current, writes ?table= (encoded), drops scoped caches", async () => {
    const calls = stubFetch(() => jsonResponse(200, { ...joined, table_id: "a b&c" }));
    const { client, result } = renderWithClient(() => useJoinTable());
    seedScopedCaches(client);
    await result.current.mutateAsync("a b&c");
    expectScopedDropped(client);
    expect(calls[0].path).toBe("/bot/tables/a%20b%26c/join");
    expect(calls[0].init?.method).toBe("POST");
    expect(getCurrentTableId()).toBe("a b&c");
    expect(getSeatToken()).toBe("seat-tok-1");
    expect(getSeatToken("a b&c")).toBe("seat-tok-1");
    expect(getSeatToken("some-other-table")).toBeNull();
    expect(new URLSearchParams(window.location.search).get("table")).toBe("a b&c");
  });

  it("a late response of the old table does not write back into the new table's cache", async () => {
    let resolveOldTables: (response: Response) => void = () => undefined;
    const oldTables = new Promise<Response>((resolve) => {
      resolveOldTables = resolve;
    });
    let tablesCalls = 0;
    const fetchMock = (path: string, _init?: RequestInit): Promise<Response> => {
      if (path === "/bot/tables") {
        tablesCalls += 1;
        // First (pre-join) read hangs; the post-join refetch answers at once.
        return tablesCalls === 1 ? oldTables : Promise.resolve(jsonResponse(200, []));
      }
      return Promise.resolve(jsonResponse(200, joined));
    };
    vi.stubGlobal("fetch", vi.fn(fetchMock));

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);
    const { result } = renderHook(() => ({ tables: useTables(), join: useJoinTable() }), {
      wrapper,
    });
    expect(result.current.tables.data).toBeUndefined();

    await result.current.join.mutateAsync("tbl1");
    await waitFor(() => expect(result.current.tables.data).toEqual([]));

    // The old table's in-flight answer finally lands — it must stay discarded.
    resolveOldTables(jsonResponse(200, [table]));
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(result.current.tables.data).toEqual([]);
    expect(client.getQueryData(TABLES_KEY)).toEqual([]);
  });

  it("a join answered after logout stores no token and switches no table", async () => {
    let resolveJoin: (response: Response) => void = () => undefined;
    const joinPromise = new Promise<Response>((resolve) => {
      resolveJoin = resolve;
    });
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string) => {
        if (path.includes("/join")) return joinPromise;
        if (path === "/bot/account/logout") return Promise.resolve(jsonResponse(200, { ok: true }));
        return Promise.resolve(jsonResponse(404, { detail: "?" }));
      }),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(ACCOUNT_ME_KEY, { id: 3, nick: "Alice", admin: false, blocked: false });
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);
    const { result } = renderHook(
      () => ({ join: useJoinTable(), logout: useLogout() }),
      { wrapper },
    );

    const pendingJoin = result.current.join.mutateAsync("tbl1");
    await result.current.logout.mutateAsync(undefined);
    resolveJoin(jsonResponse(200, joined));
    await pendingJoin;

    expect(getSeatToken("tbl1")).toBeNull();
    expect(getSeatToken()).toBeNull();
    expect(getCurrentTableId()).toBeNull();
  });

  it("a join answered after switching account stores no token and switches no table", async () => {
    let resolveJoin: (response: Response) => void = () => undefined;
    const joinPromise = new Promise<Response>((resolve) => {
      resolveJoin = resolve;
    });
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string) => {
        if (path.includes("/join")) return joinPromise;
        if (path === "/bot/account/login")
          return Promise.resolve(
            jsonResponse(200, { id: 4, nick: "Bob", admin: false, blocked: false }),
          );
        return Promise.resolve(jsonResponse(404, { detail: "?" }));
      }),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(ACCOUNT_ME_KEY, { id: 3, nick: "Alice", admin: false, blocked: false });
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);
    const { result } = renderHook(
      () => ({ join: useJoinTable(), login: useLogin() }),
      { wrapper },
    );

    const pendingJoin = result.current.join.mutateAsync("tbl1");
    await result.current.login.mutateAsync({ nick: "Bob", password: "secretpw" });
    resolveJoin(jsonResponse(200, joined));
    await pendingJoin;

    expect(getSeatToken("tbl1")).toBeNull();
    expect(getSeatToken()).toBeNull();
    expect(getCurrentTableId()).toBeNull();
  });

  describe("slow answers", () => {
    const alice = { id: 3, nick: "Alice", admin: false, blocked: false };
    const bob = { id: 4, nick: "Bob", admin: false, blocked: false };

    /** Join and `/account/me` answer when told to; login (as Bob) and logout at once. */
    function renderSlowJoin(cached?: typeof alice) {
      const answers: Record<string, (response: Response) => void> = {};
      vi.stubGlobal(
        "fetch",
        vi.fn((path: string) => {
          if (path === "/bot/account/login") return Promise.resolve(jsonResponse(200, bob));
          if (path === "/bot/account/logout") return Promise.resolve(jsonResponse(200, { ok: true }));
          return new Promise<Response>((resolve) => {
            answers[path] = resolve;
          });
        }),
      );
      const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
      if (cached) client.setQueryData(ACCOUNT_ME_KEY, cached);
      const wrapper = ({ children }: { children: ReactNode }) =>
        createElement(QueryClientProvider, { client }, children);
      const view = renderHook(
        () => ({
          me: useAccountMe(),
          join: useJoinTable(),
          login: useLogin(),
          logout: useLogout(),
        }),
        { wrapper },
      );
      const startJoin = async () => {
        act(() => view.result.current.join.mutate("tbl1"));
        await waitFor(() => expect(view.result.current.join.isPending).toBe(true));
        // Whatever else re-renders the screen while the server is still thinking.
        view.rerender();
      };
      const finishJoin = async () => {
        answers["/bot/tables/tbl1/join"](jsonResponse(200, joined));
        await waitFor(() => expect(view.result.current.join.isSuccess).toBe(true));
      };
      return { ...view, answers, startJoin, finishJoin };
    }

    function expectAtTable(entered: boolean) {
      expect(getCurrentTableId()).toBe(entered ? "tbl1" : null);
      expect(getSeatToken("tbl1")).toBe(entered ? "seat-tok-1" : null);
    }

    it("re-renders before the answer: the player still enters the table", async () => {
      const { startJoin, finishJoin } = renderSlowJoin(alice);
      await startJoin();
      await finishJoin();
      expectAtTable(true);
    });

    it("the account loads while the join is in flight: the player enters the table", async () => {
      const { result, answers, startJoin, finishJoin } = renderSlowJoin();
      await startJoin();
      answers["/bot/account/me"](jsonResponse(200, alice));
      await waitFor(() => expect(result.current.me.data).toEqual(alice));
      await finishJoin();
      expectAtTable(true);
    });

    it("the account is still not loaded when the join answers: the player enters the table", async () => {
      const { result, startJoin, finishJoin } = renderSlowJoin();
      await startJoin();
      await finishJoin();
      expect(result.current.me.data).toBeUndefined();
      expectAtTable(true);
    });

    it("account not loaded at the start, then another login: the join is ignored", async () => {
      const { result, startJoin, finishJoin } = renderSlowJoin();
      await startJoin();
      await act(() => result.current.login.mutateAsync({ nick: "Bob", password: "secretpw" }));
      await finishJoin();
      expectAtTable(false);
    });

    it("account not loaded at the start, then logout: the join is ignored", async () => {
      const { result, startJoin, finishJoin } = renderSlowJoin();
      await startJoin();
      await act(() => result.current.logout.mutateAsync(undefined));
      await finishJoin();
      expectAtTable(false);
    });

    it("account not loaded at the start, then the session turns out dead: the join is ignored", async () => {
      const { result, answers, startJoin, finishJoin } = renderSlowJoin();
      await startJoin();
      answers["/bot/account/me"](jsonResponse(401, { detail: "Not logged in." }));
      await waitFor(() => expect(result.current.me.data).toBeNull());
      await finishJoin();
      expectAtTable(false);
    });

    it("logout or an account switch after re-renders: the join is ignored", async () => {
      const first = renderSlowJoin(alice);
      await first.startJoin();
      await act(() => first.result.current.logout.mutateAsync(undefined));
      await first.finishJoin();
      expectAtTable(false);

      const second = renderSlowJoin(alice);
      await second.startJoin();
      await act(() =>
        second.result.current.login.mutateAsync({ nick: "Bob", password: "secretpw" }),
      );
      await second.finishJoin();
      expectAtTable(false);
    });
  });

  it("a 404 (unknown or invisible private table) stores nothing and selects no table", async () => {
    stubFetch(() => jsonResponse(404, { detail: "Unknown table." }));
    const { result } = renderWithClient(() => useJoinTable());
    await expect(result.current.mutateAsync("tbl1")).rejects.toMatchObject({ status: 404 });
    expect(getCurrentTableId()).toBeNull();
    expect(getSeatToken()).toBeNull();
    expect(getSeatToken("tbl1")).toBeNull();
  });
});

describe("useLeaveTable / useDeleteTable", () => {
  it("leaving the current table forgets its token, clears the current table and drops scoped caches", async () => {
    const calls = stubFetch(() =>
      jsonResponse(200, { left: true, table_id: "tbl1", host_account_id: 4 }),
    );
    storeSeatToken("tok-other", "tbl2");
    setCurrentTableId("tbl1");
    storeSeatToken("tok-1");
    const { client, result } = renderWithClient(() => useLeaveTable());
    seedScopedCaches(client);
    const listener = vi.fn();
    const unsubscribe = subscribeIdentityChange(listener);
    await result.current.mutateAsync("tbl1");
    // Leaving the current table switches away once: exactly one notification
    // (one push reconnect), not two.
    expect(listener).toHaveBeenCalledTimes(1);
    unsubscribe();
    expect(calls[0].path).toBe("/bot/tables/tbl1/leave");
    expect(getSeatToken()).toBeNull();
    expect(getSeatToken("tbl1")).toBeNull();
    expect(getSeatToken("tbl2")).toBe("tok-other");
    expect(getCurrentTableId()).toBeNull();
    expect(new URLSearchParams(window.location.search).has("table")).toBe(false);
    expectScopedDropped(client);
  });

  it("leaving a table that is not current keeps the current table, its token and the scoped caches", async () => {
    stubFetch(() => jsonResponse(200, { left: true, table_id: "tbl1", host_account_id: 4 }));
    setCurrentTableId("tbl2");
    storeSeatToken("tok-2");
    storeSeatToken("tok-1", "tbl1");
    const { client, result } = renderWithClient(() => useLeaveTable());
    seedScopedCaches(client);
    client.setQueryData(TABLES_KEY, [table]);
    await result.current.mutateAsync("tbl1");
    expect(getCurrentTableId()).toBe("tbl2");
    expect(getSeatToken()).toBe("tok-2");
    expect(getSeatToken("tbl1")).toBeNull();
    // Not current: no identity reset — scoped caches keep their data, only the
    // tables list is invalidated.
    expect(client.getQueryData(["playerData", "local"])).toEqual({ stale: true });
    expect(client.getQueryData(["history", "activity"])).toEqual({ stale: true });
    expect(client.getQueryState(TABLES_KEY)).toMatchObject({ isInvalidated: true });
  });

  it("deleting the current table DELETEs the encoded path, forgets its token and clears the current table", async () => {
    const calls = stubFetch(() => jsonResponse(200, { ok: true }));
    storeSeatToken("tok-1", "tbl1");
    setCurrentTableId("tbl1");
    const { client, result } = renderWithClient(() => useDeleteTable());
    seedScopedCaches(client);
    await result.current.mutateAsync("tbl1");
    expect(calls[0].path).toBe("/bot/tables/tbl1");
    expect(calls[0].init?.method).toBe("DELETE");
    expect(getSeatToken("tbl1")).toBeNull();
    expect(getCurrentTableId()).toBeNull();
    expect(new URLSearchParams(window.location.search).has("table")).toBe(false);
    expectScopedDropped(client);
  });
});

describe("useInviteToTable", () => {
  it("posts exactly the invite body; a 403 (not the host) reaches the caller", async () => {
    const calls = stubFetch(() =>
      jsonResponse(403, { detail: "Only the table host can invite." }),
    );
    const { result } = renderWithClient(() => useInviteToTable());
    await expect(
      result.current.mutateAsync({ tableId: "tbl1", nick: "Bob" }),
    ).rejects.toMatchObject({ status: 403, message: "Only the table host can invite." });
    expect(calls[0].path).toBe("/bot/tables/tbl1/invite");
    expect(bodyOf(calls[0])).toEqual({ nick: "Bob" });
  });
});

describe("lobby hub chat + online", () => {
  const messages = [
    { seq: 1, sender: "Alice", text: "hi", at: 10 },
    { seq: 2, sender: "Bob", text: "yo", at: 11 },
  ];

  /** Stub behaving like the backend's `messages_after(after)`: seqs restart with the log. */
  function hubStub(log: HubChatMessage[]) {
    return stubFetch((path) => {
      const after = Number(new URL(`http://x${path}`).searchParams.get("after") ?? 0);
      return jsonResponse(200, { messages: log.filter((m) => m.seq > after) });
    });
  }

  it("useLobbyChat probes with ?after=<lastSeq-1> and merges the tail without duplicates", async () => {
    const log: HubChatMessage[] = [...messages];
    const calls = hubStub(log);
    const { result } = renderWithClient(() => useLobbyChat());
    await waitFor(() => expect(result.current.data).toEqual(messages));
    expect(calls[0].path).toBe("/bot/lobby-hub/chat?after=0");

    log.push({ seq: 3, sender: "Carol", text: "third", at: 12 });
    await act(async () => {
      await result.current.refetch();
    });
    // Probe from seq 2-1: the known tail (seq 2) must come back and match.
    expect(calls[1].path).toBe("/bot/lobby-hub/chat?after=1");
    await waitFor(() =>
      expect(result.current.data).toEqual([
        ...messages,
        { seq: 3, sender: "Carol", text: "third", at: 12 },
      ]),
    );
  });

  it("a line sent during a poll does not disappear when the poll lands", async () => {
    const log: HubChatMessage[] = [...messages];
    let resolveProbe: (response: Response) => void = () => undefined;
    const probePromise = new Promise<Response>((resolve) => {
      resolveProbe = resolve;
    });
    let probes = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string, init?: RequestInit) => {
        if (init?.method === "POST") {
          const sent: HubChatMessage = { seq: 3, sender: "Alice", text: "third", at: 12 };
          log.push(sent);
          return Promise.resolve(jsonResponse(200, { messages: [...log] }));
        }
        const after = Number(new URL(`http://x${path}`).searchParams.get("after") ?? 0);
        if (after === 1 && (probes += 1) === 1) return probePromise;
        return Promise.resolve(
          jsonResponse(200, { messages: log.filter((m) => m.seq > after) }),
        );
      }),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);
    const { result } = renderHook(
      () => ({ chat: useLobbyChat(), send: useSendLobbyChat() }),
      { wrapper },
    );
    await waitFor(() => expect(result.current.chat.data).toEqual(messages));

    let refetchPromise: Promise<unknown> = Promise.resolve();
    act(() => {
      refetchPromise = result.current.chat.refetch().catch(() => undefined) as Promise<unknown>;
    });
    // The send lands (and caches seq 3) while the probe poll is still in flight;
    // the poll then answers with the pre-send tail only.
    await result.current.send.mutateAsync("third");
    expect(client.getQueryData(LOBBY_CHAT_KEY)).toHaveLength(3);

    resolveProbe(jsonResponse(200, { messages: [messages[1]] }));
    await act(async () => {
      await refetchPromise;
    });
    await waitFor(() =>
      expect(result.current.chat.data).toEqual([
        ...messages,
        { seq: 3, sender: "Alice", text: "third", at: 12 },
      ]),
    );
  });

  it("backend restart below the cached seq: empty probe tail triggers a full read that replaces the list", async () => {
    const log: HubChatMessage[] = [
      { seq: 1, sender: "A", text: "one", at: 1 },
      { seq: 2, sender: "A", text: "two", at: 2 },
      { seq: 3, sender: "A", text: "three", at: 3 },
    ];
    const calls = hubStub(log);
    const { result } = renderWithClient(() => useLobbyChat());
    await waitFor(() => expect(result.current.data).toEqual(log));

    // Restarted hub: seqs start at 1 again, `messages_after(2)` on the new log is
    // empty — only the probe mismatch + full read can notice.
    const restarted: HubChatMessage[] = [
      { seq: 1, sender: "B", text: "fresh one", at: 100 },
      { seq: 2, sender: "B", text: "fresh two", at: 101 },
    ];
    log.splice(0, log.length, ...restarted);
    await act(async () => {
      await result.current.refetch();
    });
    expect(calls[1].path).toBe("/bot/lobby-hub/chat?after=2");
    expect(calls[2].path).toBe("/bot/lobby-hub/chat?after=0");
    await waitFor(() => expect(result.current.data).toEqual(restarted));
  });

  it("backend restart already past the cached seq: mismatched tail triggers a full read", async () => {
    const log: HubChatMessage[] = [
      { seq: 1, sender: "A", text: "one", at: 1 },
      { seq: 2, sender: "A", text: "two", at: 2 },
      { seq: 3, sender: "A", text: "three", at: 3 },
    ];
    const calls = hubStub(log);
    const { result } = renderWithClient(() => useLobbyChat());
    await waitFor(() => expect(result.current.data).toEqual(log));

    const restarted: HubChatMessage[] = [1, 2, 3, 4, 5].map((seq) => ({
      seq,
      sender: "B",
      text: `fresh ${seq}`,
      at: 99 + seq,
    }));
    log.splice(0, log.length, ...restarted);
    await act(async () => {
      await result.current.refetch();
    });
    // Probe returns the NEW seq 3 (at 102 ≠ cached at 3) → mismatch → full read.
    expect(calls[1].path).toBe("/bot/lobby-hub/chat?after=2");
    expect(calls[2].path).toBe("/bot/lobby-hub/chat?after=0");
    await waitFor(() => expect(result.current.data).toEqual(restarted));
  });

  it("backend restart with an empty chat: the old lines disappear, new ones show up", async () => {
    const log: HubChatMessage[] = [...messages];
    hubStub(log);
    const { result } = renderWithClient(() => useLobbyChat());
    await waitFor(() => expect(result.current.data).toEqual(messages));

    log.length = 0;
    await act(async () => {
      await result.current.refetch();
    });
    await waitFor(() => expect(result.current.data).toEqual([]));

    const fresh = { seq: 1, sender: "Carol", text: "first again", at: 100 };
    log.push(fresh);
    await act(async () => {
      await result.current.refetch();
    });
    await waitFor(() => expect(result.current.data).toEqual([fresh]));
  });

  it("a line sent during the full read after a restart survives its empty answer", async () => {
    const fresh = { seq: 1, sender: "Alice", text: "anyone?", at: 100 };
    let restarted = false;
    let resolveFull: (response: Response) => void = () => undefined;
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string, init?: RequestInit) => {
        if (init?.method === "POST") return Promise.resolve(jsonResponse(200, { messages: [fresh] }));
        if (!restarted) return Promise.resolve(jsonResponse(200, { messages }));
        if (path.endsWith("after=0")) {
          return new Promise<Response>((resolve) => {
            resolveFull = resolve;
          });
        }
        return Promise.resolve(jsonResponse(200, { messages: [] }));
      }),
    );
    const { result } = renderWithClient(() => ({ chat: useLobbyChat(), send: useSendLobbyChat() }));
    await waitFor(() => expect(result.current.chat.data).toEqual(messages));

    restarted = true;
    let poll: Promise<unknown> = Promise.resolve();
    act(() => {
      poll = result.current.chat.refetch();
    });
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(3));
    await act(() => result.current.send.mutateAsync("anyone?"));
    resolveFull(jsonResponse(200, { messages: [] }));
    await act(async () => {
      await poll;
    });
    await waitFor(() => expect(result.current.chat.data).toEqual([fresh]));
  });

  it("mergeHubChatMessages dedupes overlaps, replaces on seq reset and stays bounded", () => {
    const msg = (seq: number): HubChatMessage => ({ seq, sender: "A", text: `m${seq}`, at: seq });
    expect(mergeHubChatMessages([msg(1), msg(2)], [msg(2), msg(3)])).toEqual([
      msg(1),
      msg(2),
      msg(3),
    ]);
    expect(mergeHubChatMessages([msg(5), msg(6)], [msg(1)])).toEqual([msg(1)]);
    expect(mergeHubChatMessages([msg(1)], [])).toEqual([msg(1)]);
    const many = Array.from({ length: HUB_CHAT_LIMIT + 50 }, (_, i) => msg(i + 1));
    const merged = mergeHubChatMessages(undefined, many);
    expect(merged).toHaveLength(HUB_CHAT_LIMIT);
    expect(merged[0].seq).toBe(51);
  });

  it("useSendLobbyChat posts the text and merges the answer into the cache (no duplicates)", async () => {
    const calls = stubFetch(() => jsonResponse(200, { messages }));
    const { client, result } = renderWithClient(() => useSendLobbyChat());
    client.setQueryData(LOBBY_CHAT_KEY, [messages[0]]);
    await expect(result.current.mutateAsync("yo")).resolves.toEqual(messages);
    expect(calls[0].path).toBe("/bot/lobby-hub/chat");
    expect(bodyOf(calls[0])).toEqual({ text: "yo" });
    expect(client.getQueryData(LOBBY_CHAT_KEY)).toEqual(messages);
  });

  it("an empty chat line reaches the caller as a 422", async () => {
    stubFetch(() => jsonResponse(422, { detail: "The message is empty." }));
    const { result } = renderWithClient(() => useSendLobbyChat());
    await expect(result.current.mutateAsync("")).rejects.toMatchObject({ status: 422 });
  });

  it("useOnlineAccounts unwraps the online list", async () => {
    const online = [{ account_id: 3, nick: "Alice", admin: true }];
    const calls = stubFetch(() => jsonResponse(200, { online }));
    const { result } = renderWithClient(() => useOnlineAccounts());
    await waitFor(() => expect(result.current.data).toEqual(online));
    expect(calls[0].path).toBe("/bot/lobby-hub/online");
  });

  it("a 401 (not logged in) reaches the caller on hub reads", async () => {
    stubFetch(() => jsonResponse(401, { detail: "Log in first." }));
    const { result } = renderWithClient(() => useOnlineAccounts());
    await waitFor(() => expect(result.current.isError).toBe(true));
    expect((result.current.error as FetchJsonError).status).toBe(401);
  });
});
