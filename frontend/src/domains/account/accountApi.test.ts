/*
 * Account hooks (T-0836) against the `src/api/routers/accounts.py` shapes: the
 * session cookie rides on every request (`credentials: "include"`), register maps
 * `inviteToken` onto the wire `invite_token`, and backend errors (401/403/422)
 * reach the caller as `FetchJsonError` with `.status` intact. `/account/me` reads
 * a 401 as "not logged in" (`null`) — local play without an account lands there.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { createElement } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  clearAllTableSeatTokens,
  clearSeatToken,
  getCurrentTableId,
  getSeatToken,
  setCurrentTableId,
  storeSeatToken,
} from "@/api/actorIdentity";
import { FetchJsonError } from "@/api/fetchJson";
import { TABLES_KEY, useTables } from "./tablesApi";
import {
  ACCOUNT_ME_KEY,
  INVITES_KEY,
  useAccountMe,
  useBlockAccount,
  useCreateInvite,
  useDeleteAccount,
  useInvites,
  useAccounts,
  useLogin,
  useLogout,
  useRegister,
  useResetPassword,
  useRevokeInvite,
  useUnblockAccount,
} from "./accountApi";

const account = { id: 3, nick: "Alice", admin: false, blocked: false };

type RecordedCall = { path: string; init?: RequestInit };

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

/** Fetch stub: `handler(path)` picks the response; every call is recorded. */
function stubFetch(handler: (path: string) => Response) {
  const calls: RecordedCall[] = [];
  const fetchMock = (path: string, init?: RequestInit): Promise<Response> => {
    calls.push({ path, init });
    return Promise.resolve(handler(path));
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

afterEach(() => {
  vi.unstubAllGlobals();
  resetIdentityState();
});

/** Real dynamic (identity/table-scoped) roots vs the static catalog roots. */
const DYNAMIC_KEYS: readonly unknown[][] = [
  ["network", "me"],
  ["history", "activity"],
  ["battle"],
  ["chat", "p1"],
  ["playerData", "local"],
  ["tables"],
  ["lobbyHub", "chat"],
  ["lobbyHub", "online"],
  ["account", "invites"],
  ["account", "accounts"],
  ["offers"],
];
const STATIC_KEYS: readonly unknown[][] = [
  ["factions"],
  ["engineConfig"],
  ["rules", "index"],
  ["factionBriefing", "sol"],
];

function seedCaches(client: QueryClient) {
  for (const key of [...DYNAMIC_KEYS, ...STATIC_KEYS]) {
    client.setQueryData(key, { stale: true });
  }
}

function expectDynamicDropped(client: QueryClient) {
  for (const key of DYNAMIC_KEYS) {
    expect(client.getQueryData(key), JSON.stringify(key)).toBeUndefined();
  }
  for (const key of STATIC_KEYS) {
    expect(client.getQueryData(key), JSON.stringify(key)).toEqual({ stale: true });
  }
}

describe("useAccountMe", () => {
  it("returns the logged-in account and sends the session cookie", async () => {
    const calls = stubFetch(() => jsonResponse(200, account));
    const { result } = renderWithClient(() => useAccountMe());
    await waitFor(() => expect(result.current.data).toEqual(account));
    expect(calls).toHaveLength(1);
    expect(calls[0].path).toBe("/bot/account/me");
    expect(calls[0].init?.credentials).toBe("include");
  });

  it("a plain 401 (nothing cached) reads as null and resets nothing (no loop)", async () => {
    const calls = stubFetch(() => jsonResponse(401, { detail: "Not logged in." }));
    const { client, result } = renderWithClient(() => useAccountMe());
    client.setQueryData(["battle"], { stale: true });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toBeNull();
    expect(result.current.error).toBeNull();
    expect(client.getQueryData(["battle"])).toEqual({ stale: true });
    expect(calls.filter((c) => c.path === "/bot/account/me")).toHaveLength(1);
  });

  it("a 401 with a previous account cached drops every identity-scoped cache, once", async () => {
    const calls = stubFetch(() => jsonResponse(401, { detail: "Not logged in." }));
    // Seed BEFORE mount: the fresh cached account mounts without fetching
    // (staleTime 60 s), exactly like a session that expires mid-visit.
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    seedCaches(client);
    client.setQueryData(ACCOUNT_ME_KEY, account);
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);
    const { result } = renderHook(() => useAccountMe(), { wrapper });
    await waitFor(() => expect(result.current.data).toEqual(account));
    expect(calls).toHaveLength(0);

    await act(async () => {
      await result.current.refetch();
    });
    await waitFor(() => expect(result.current.data).toBeNull());
    expect(client.getQueryData(ACCOUNT_ME_KEY)).toBeNull();
    expectDynamicDropped(client);
    expect(calls.filter((c) => c.path === "/bot/account/me")).toHaveLength(1);
  });

  it("a 500 still reaches the caller as an error with its status", async () => {
    stubFetch(() => jsonResponse(500, { detail: "boom" }));
    const { result } = renderWithClient(() => useAccountMe());
    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeInstanceOf(FetchJsonError);
    expect((result.current.error as FetchJsonError).status).toBe(500);
  });
});

describe("login / register / logout", () => {
  it("useLogin posts nick+password with cookies, drops scoped caches and seeds me", async () => {
    const calls = stubFetch(() => jsonResponse(200, account));
    const { client, result } = renderWithClient(() => useLogin());
    seedCaches(client);
    client.setQueryData(ACCOUNT_ME_KEY, { ...account, id: 99, nick: "Previous" });
    await expect(
      result.current.mutateAsync({ nick: "Alice", password: "secretpw" }),
    ).resolves.toEqual(account);
    expect(calls[0].path).toBe("/bot/account/login");
    expect(calls[0].init?.method).toBe("POST");
    expect(calls[0].init?.credentials).toBe("include");
    expect(bodyOf(calls[0])).toEqual({ nick: "Alice", password: "secretpw" });
    expect(client.getQueryData(ACCOUNT_ME_KEY)).toEqual(account);
    expectDynamicDropped(client);
  });

  it("a wrong password reaches the caller as a 401 FetchJsonError", async () => {
    stubFetch(() => jsonResponse(401, { detail: "Invalid nick or password." }));
    const { result } = renderWithClient(() => useLogin());
    const failure = await result.current
      .mutateAsync({ nick: "Alice", password: "wrong" })
      .catch((error: unknown) => error);
    expect(failure).toBeInstanceOf(FetchJsonError);
    expect((failure as FetchJsonError).status).toBe(401);
    expect((failure as FetchJsonError).message).toBe("Invalid nick or password.");
  });

  it("useRegister sends invite_token on the wire, drops scoped caches and logs in", async () => {
    const calls = stubFetch(() => jsonResponse(201, account));
    const { client, result } = renderWithClient(() => useRegister());
    seedCaches(client);
    await expect(
      result.current.mutateAsync({
        inviteToken: "raw-invite",
        nick: "Alice",
        password: "secretpw",
      }),
    ).resolves.toEqual(account);
    expect(calls[0].path).toBe("/bot/account/register");
    expect(bodyOf(calls[0])).toEqual({
      invite_token: "raw-invite",
      nick: "Alice",
      password: "secretpw",
    });
    expect(client.getQueryData(ACCOUNT_ME_KEY)).toEqual(account);
    expectDynamicDropped(client);
  });

  it("a used invite reaches the caller as a 422", async () => {
    stubFetch(() => jsonResponse(422, { detail: "This invite has already been used." }));
    const { result } = renderWithClient(() => useRegister());
    await expect(
      result.current.mutateAsync({
        inviteToken: "raw-invite",
        nick: "Alice",
        password: "secretpw",
      }),
    ).rejects.toMatchObject({ status: 422, message: "This invite has already been used." });
  });

  it("useLogout posts, clears scoped caches + me, all table buckets and the current table (plain token stays)", async () => {
    const calls = stubFetch(() => jsonResponse(200, { ok: true }));
    const { client, result } = renderWithClient(() => useLogout());
    seedCaches(client);
    client.setQueryData(ACCOUNT_ME_KEY, account);
    storeSeatToken("plainTok");
    storeSeatToken("tok1", "tbl1");
    storeSeatToken("tok2", "tbl2");
    setCurrentTableId("tbl1");
    expect(getSeatToken()).toBe("tok1");

    await result.current.mutateAsync(undefined);
    expect(calls[0].path).toBe("/bot/account/logout");
    expect(calls[0].init?.method).toBe("POST");
    expect(client.getQueryData(ACCOUNT_ME_KEY)).toBeNull();
    expectDynamicDropped(client);
    expect(getCurrentTableId()).toBeNull();
    expect(new URLSearchParams(window.location.search).has("table")).toBe(false);
    expect(getSeatToken("tbl1")).toBeNull();
    expect(getSeatToken("tbl2")).toBeNull();
    expect(sessionStorage.getItem("custodian.token")).toBe("plainTok");
    expect(getSeatToken()).toBe("plainTok");
  });

  it("mounted data whose post-login refetch fails stays dropped (no previous data resurfaces)", async () => {
    let tablesCalls = 0;
    stubFetch((path) => {
      if (path === "/bot/account/login") return jsonResponse(200, account);
      if (path === "/bot/tables") {
        tablesCalls += 1;
        return tablesCalls === 1
          ? jsonResponse(200, [{ table_id: "old-table" }])
          : jsonResponse(500, { detail: "boom" });
      }
      return jsonResponse(404, { detail: "?" });
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);
    const { result } = renderHook(() => ({ tables: useTables(), login: useLogin() }), {
      wrapper,
    });
    await waitFor(() => expect(result.current.tables.data).toEqual([{ table_id: "old-table" }]));

    await result.current.login.mutateAsync({ nick: "Alice", password: "secretpw" });
    await waitFor(() => expect(result.current.tables.isError).toBe(true));
    expect(result.current.tables.data).toBeUndefined();
    expect(client.getQueryData(TABLES_KEY)).toBeUndefined();
    expect(client.getQueryData(ACCOUNT_ME_KEY)).toEqual(account);
  });
});

describe("late /account/me answers and the account-switch table rule", () => {
  const bob = { ...account, id: 4, nick: "Bob" };

  function deferredMe() {
    let resolveMe: (response: Response) => void = () => undefined;
    const promise = new Promise<Response>((resolve) => {
      resolveMe = resolve;
    });
    return { promise, resolveMe };
  }

  function renderManual<T>(client: QueryClient, hook: () => T) {
    const wrapper = ({ children }: { children: ReactNode }) =>
      createElement(QueryClientProvider, { client }, children);
    return renderHook(hook, { wrapper });
  }

  it("login lands while a me GET is in flight: the late 401 changes nothing", async () => {
    const { promise: mePromise, resolveMe } = deferredMe();
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string) => {
        if (path === "/bot/account/me") return mePromise;
        if (path === "/bot/account/login") return Promise.resolve(jsonResponse(200, bob));
        return Promise.resolve(jsonResponse(404, { detail: "?" }));
      }),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { result } = renderManual(client, () => ({
      me: useAccountMe(),
      login: useLogin(),
    }));

    await result.current.login.mutateAsync({ nick: "Bob", password: "secretpw" });
    expect(client.getQueryData(ACCOUNT_ME_KEY)).toEqual(bob);

    resolveMe(jsonResponse(401, { detail: "Not logged in." }));
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(client.getQueryData(ACCOUNT_ME_KEY)).toEqual(bob);
    await waitFor(() => expect(result.current.me.data).toEqual(bob));
  });

  it("logout lands while a me GET is in flight: the late 200 does not bring the account back", async () => {
    const { promise: mePromise, resolveMe } = deferredMe();
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string) => {
        if (path === "/bot/account/me") return mePromise;
        if (path === "/bot/account/logout") return Promise.resolve(jsonResponse(200, { ok: true }));
        return Promise.resolve(jsonResponse(404, { detail: "?" }));
      }),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(ACCOUNT_ME_KEY, account);
    const { result } = renderManual(client, () => ({
      me: useAccountMe(),
      logout: useLogout(),
    }));
    await waitFor(() => expect(result.current.me.data).toEqual(account));

    let refetchPromise: Promise<unknown> = Promise.resolve();
    act(() => {
      refetchPromise = result.current.me.refetch().catch(() => undefined) as Promise<unknown>;
    });
    await result.current.logout.mutateAsync(undefined);
    expect(client.getQueryData(ACCOUNT_ME_KEY)).toBeNull();

    resolveMe(jsonResponse(200, account));
    await act(async () => {
      await refetchPromise;
    });
    expect(client.getQueryData(ACCOUNT_ME_KEY)).toBeNull();
    await waitFor(() => expect(result.current.me.data).toBeNull());
  });

  it("cached A -> 401 -> login B: no A table token or current table survives (plain token stays)", async () => {
    stubFetch((path) => {
      if (path === "/bot/account/me") return jsonResponse(401, { detail: "Not logged in." });
      if (path === "/bot/account/login") return jsonResponse(200, bob);
      return jsonResponse(404, { detail: "?" });
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(ACCOUNT_ME_KEY, account);
    const { result } = renderManual(client, () => ({
      me: useAccountMe(),
      login: useLogin(),
    }));
    storeSeatToken("plainTok");
    setCurrentTableId("tblX");
    storeSeatToken("tokX");

    await act(async () => {
      await result.current.me.refetch();
    });
    expect(client.getQueryData(ACCOUNT_ME_KEY)).toBeNull();
    expect(getCurrentTableId()).toBeNull();
    expect(getSeatToken("tblX")).toBeNull();
    expect(getSeatToken()).toBe("plainTok");

    await result.current.login.mutateAsync({ nick: "Bob", password: "secretpw" });
    expect(client.getQueryData(ACCOUNT_ME_KEY)).toEqual(bob);
    expect(getCurrentTableId()).toBeNull();
    expect(getSeatToken("tblX")).toBeNull();
  });

  it("login as a different account drops the tables; logging in again as the same account keeps them", async () => {
    stubFetch((path) =>
      path === "/bot/account/login"
        ? jsonResponse(200, bob)
        : jsonResponse(404, { detail: "?" }),
    );
    const { client, result } = renderWithClient(() => useLogin());
    client.setQueryData(ACCOUNT_ME_KEY, account);
    setCurrentTableId("tblX");
    storeSeatToken("tokX");

    await result.current.mutateAsync({ nick: "Bob", password: "secretpw" });
    expect(getCurrentTableId()).toBeNull();
    expect(getSeatToken("tblX")).toBeNull();

    setCurrentTableId("tblX");
    storeSeatToken("tokX");
    await result.current.mutateAsync({ nick: "Bob", password: "secretpw" });
    expect(getCurrentTableId()).toBe("tblX");
    expect(getSeatToken()).toBe("tokX");
  });

  // A token with no recorded owner is adopted by the login on purpose: that is what
  // keeps a `?table=X&token=Y` seat link working. Join tokens always have an owner.
  it("refresh at ?table=X with nothing cached: login keeps table X", async () => {
    stubFetch(() => jsonResponse(200, account));
    const { result } = renderWithClient(() => useLogin());
    setCurrentTableId("tblX");
    storeSeatToken("tokX");

    await result.current.mutateAsync({ nick: "Alice", password: "secretpw" });
    expect(getCurrentTableId()).toBe("tblX");
    expect(getSeatToken()).toBe("tokX");
    expect(new URLSearchParams(window.location.search).get("table")).toBe("tblX");
  });

  it("a 401 with nothing cached keeps the current table", async () => {
    stubFetch(() => jsonResponse(401, { detail: "Not logged in." }));
    const { result } = renderWithClient(() => useAccountMe());
    setCurrentTableId("tblX");
    storeSeatToken("tokX");
    await waitFor(() => expect(result.current.data).toBeNull());
    expect(getCurrentTableId()).toBe("tblX");
    expect(getSeatToken()).toBe("tokX");
  });
});

describe("table tokens after a page reload (nothing cached, only sessionStorage and the URL left)", () => {
  const bob = { ...account, id: 4, nick: "Bob" };

  /** A fresh page: new module instances, new query cache. */
  async function loadPage(me: () => Response) {
    vi.resetModules();
    const identity = await import("@/api/actorIdentity");
    const api = await import("./accountApi");
    const { useJoinTable } = await import("./tablesApi");
    identity.readCurrentTableId();
    identity.readSeatToken();
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string, init?: RequestInit) => {
        if (path === "/bot/account/me") return Promise.resolve(me());
        if (path === "/bot/tables/tblX/join")
          return Promise.resolve(
            jsonResponse(200, { table_id: "tblX", account_id: account.id, token: "tokX" }),
          );
        const { nick } = JSON.parse(init?.body as string) as { nick: string };
        return Promise.resolve(jsonResponse(200, nick === "Bob" ? bob : account));
      }),
    );
    const view = renderWithClient(() => ({
      me: api.useAccountMe(),
      login: api.useLogin(),
      register: api.useRegister(),
      join: useJoinTable(),
    }));
    const login = (nick: string) =>
      act(() => view.result.current.login.mutateAsync({ nick, password: "secretpw" }));
    return { ...view, identity, login };
  }
  const loggedOut = () => jsonResponse(401, { detail: "Not logged in." });

  /** Alice logs in, sits at table X, then the page reloads with this `/account/me`. */
  async function aliceSitsThenReload(me: () => Response) {
    const before = await loadPage(loggedOut);
    await waitFor(() => expect(before.result.current.me.data).toBeNull());
    await before.login("Alice");
    before.identity.storeSeatToken("tokPlain", null);
    before.identity.storeSeatToken("tokX", "tblX");
    before.identity.setCurrentTableId("tblX");
    before.unmount();
    const after = await loadPage(me);
    expect(after.identity.getSeatToken()).toBe("tokX");
    return after;
  }

  it("A's session expired: B logging in never gets A's token or table", async () => {
    const { result, identity, login } = await aliceSitsThenReload(loggedOut);
    await waitFor(() => expect(result.current.me.data).toBeNull());
    await login("Bob");
    expect(identity.getSeatToken("tblX")).toBeNull();
    expect(identity.getCurrentTableId()).toBeNull();
    expect(identity.backendSocketUrl()).not.toContain("tokX");
    // Local play's token has no table and no owner: untouched.
    expect(identity.getSeatToken()).toBe("tokPlain");
  });

  it("A's session expired: A logging in again is back at the table", async () => {
    const { result, identity, login } = await aliceSitsThenReload(loggedOut);
    await waitFor(() => expect(result.current.me.data).toBeNull());
    await login("Alice");
    expect(identity.getCurrentTableId()).toBe("tblX");
    expect(identity.getSeatToken()).toBe("tokX");
  });

  it("A's session expired: B registering never gets A's token or table", async () => {
    const { result, identity } = await aliceSitsThenReload(loggedOut);
    await waitFor(() => expect(result.current.me.data).toBeNull());
    await act(() =>
      result.current.register.mutateAsync({
        inviteToken: "raw-invite",
        nick: "Bob",
        password: "secretpw",
      }),
    );
    expect(identity.getSeatToken("tblX")).toBeNull();
    expect(identity.getCurrentTableId()).toBeNull();
  });

  /** `/account/me` fails on Alice's page, she joins table X anyway; her session then
   *  expires and the page reloads. */
  async function aliceJoinsUnloadedThenReload() {
    const before = await loadPage(() => jsonResponse(500, { detail: "boom" }));
    await waitFor(() => expect(before.result.current.me.isError).toBe(true));
    await act(() => before.result.current.join.mutateAsync("tblX"));
    before.unmount();
    const after = await loadPage(loggedOut);
    expect(after.identity.getSeatToken()).toBe("tokX");
    await waitFor(() => expect(after.result.current.me.data).toBeNull());
    return after;
  }

  it("A joined while /account/me was failing: B logging in never gets A's token or table", async () => {
    const { identity, login } = await aliceJoinsUnloadedThenReload();
    await login("Bob");
    expect(identity.getSeatToken("tblX")).toBeNull();
    expect(identity.getCurrentTableId()).toBeNull();
  });

  it("A joined while /account/me was failing: A logging in again is back at the table", async () => {
    const { identity, login } = await aliceJoinsUnloadedThenReload();
    await login("Alice");
    expect(identity.getCurrentTableId()).toBe("tblX");
    expect(identity.getSeatToken()).toBe("tokX");
  });

  it("the cookie already belongs to B: loading the account drops A's token and data", async () => {
    let answerMe: (response: Response) => void = () => undefined;
    const me = new Promise<Response>((resolve) => {
      answerMe = resolve;
    });
    const { client, result, identity } = await aliceSitsThenReload(() => me as unknown as Response);
    client.setQueryData(["playerData", "local"], { stale: true });
    answerMe(jsonResponse(200, bob));
    await waitFor(() => expect(result.current.me.data).toEqual(bob));
    expect(identity.getSeatToken("tblX")).toBeNull();
    expect(identity.getCurrentTableId()).toBeNull();
    expect(client.getQueryData(["playerData", "local"])).toBeUndefined();
  });

  it("the cookie is still A's: loading the account keeps the table", async () => {
    const { result, identity } = await aliceSitsThenReload(() => jsonResponse(200, account));
    await waitFor(() => expect(result.current.me.data).toEqual(account));
    expect(identity.getSeatToken()).toBe("tokX");
  });
});

describe("admin invites and accounts", () => {
  type ListAction = () => {
    list: { data?: unknown };
    act: (id: number) => Promise<unknown>;
  };
  const listActions: [string, ListAction][] = [
    [
      "useCreateInvite",
      () => {
        const create = useCreateInvite();
        return { list: useInvites(), act: () => create.mutateAsync() };
      },
    ],
    ["useRevokeInvite", () => ({ list: useInvites(), act: useRevokeInvite().mutateAsync })],
    ["useBlockAccount", () => ({ list: useAccounts(), act: useBlockAccount().mutateAsync })],
    ["useDeleteAccount", () => ({ list: useAccounts(), act: useDeleteAccount().mutateAsync })],
  ];
  it.each(listActions)("%s ends after the list refresh, and still succeeds when that fails", async (_name, hook) => {
    let failRefresh: () => void = () => undefined;
    let reads = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn((_path: string, init?: RequestInit) => {
        if ((init?.method ?? "GET") !== "GET") return Promise.resolve(jsonResponse(200, { ok: true }));
        reads += 1;
        if (reads === 1) return Promise.resolve(jsonResponse(200, []));
        return new Promise<Response>((resolve) => {
          failRefresh = () => resolve(jsonResponse(500, { detail: "boom" }));
        });
      }),
    );
    const { result } = renderWithClient(hook);
    await waitFor(() => expect(result.current.list.data).toEqual([]));
    let ended = false;
    const action = result.current.act(3).then((answer) => {
      ended = true;
      return answer;
    });
    await waitFor(() => expect(reads).toBe(2));
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)));
    expect(ended).toBe(false);
    failRefresh();
    await expect(action).resolves.toEqual({ ok: true });
  });

  it("useInvites lists invites; useCreateInvite returns the raw token once and invalidates", async () => {
    const created = { id: 7, token: "raw-invite", expires_at: 123 };
    const calls = stubFetch(() => jsonResponse(201, created));
    const { client, result } = renderWithClient(() => useCreateInvite());
    client.setQueryData(INVITES_KEY, []);
    await expect(result.current.mutateAsync(undefined)).resolves.toEqual(created);
    expect(calls[0].path).toBe("/bot/admin/invites");
    expect(calls[0].init?.method).toBe("POST");
    expect(client.getQueryState(INVITES_KEY)?.isInvalidated).toBe(true);
  });

  it("useInvites reads the list from GET /admin/invites", async () => {
    const invites = [{ id: 1, status: "unused", created_at: 1, expires_at: 2 }];
    const calls = stubFetch(() => jsonResponse(200, invites));
    const { result } = renderWithClient(() => useInvites());
    await waitFor(() => expect(result.current.data).toEqual(invites));
    expect(calls[0].path).toBe("/bot/admin/invites");
    expect(calls[0].init?.method ?? "GET").toBe("GET");
  });

  it("useRevokeInvite DELETEs by id; a 403 for non-admins reaches the caller", async () => {
    const calls = stubFetch(() => jsonResponse(403, { detail: "Admin only." }));
    const { result } = renderWithClient(() => useRevokeInvite());
    await expect(result.current.mutateAsync(7)).rejects.toMatchObject({ status: 403 });
    expect(calls[0].path).toBe("/bot/admin/invites/7");
    expect(calls[0].init?.method).toBe("DELETE");
  });

  it("useAccounts reads the list (a real array); block/unblock/reset/delete hit their wire shapes", async () => {
    const accountList = [account, { ...account, id: 4, nick: "Bob", blocked: true }];
    const calls = stubFetch((path) =>
      path.endsWith("/reset-password")
        ? jsonResponse(200, { ok: true })
        : path.endsWith("/block")
          ? jsonResponse(200, { ...account, blocked: true })
          : path.endsWith("/unblock")
            ? jsonResponse(200, { ...account, blocked: false })
            : path.endsWith("/admin/accounts")
              ? jsonResponse(200, accountList)
              : jsonResponse(200, { ok: true }),
    );
    const accounts = renderWithClient(() => useAccounts());
    await waitFor(() => expect(accounts.result.current.data).toEqual(accountList));
    expect(calls[0].path).toBe("/bot/admin/accounts");

    const blocker = renderWithClient(() => useBlockAccount());
    await expect(blocker.result.current.mutateAsync(3)).resolves.toMatchObject({
      blocked: true,
    });
    expect(calls[1].path).toBe("/bot/admin/accounts/3/block");
    expect(bodyOf(calls[1])).toEqual({});

    const unblocker = renderWithClient(() => useUnblockAccount());
    await expect(unblocker.result.current.mutateAsync(4)).resolves.toMatchObject({
      blocked: false,
    });
    expect(calls[2].path).toBe("/bot/admin/accounts/4/unblock");
    expect(calls[2].init?.method).toBe("POST");
    expect(bodyOf(calls[2])).toEqual({});

    const resetter = renderWithClient(() => useResetPassword());
    await resetter.result.current.mutateAsync({ accountId: 3, password: "new-secret" });
    expect(calls[3].path).toBe("/bot/admin/accounts/3/reset-password");
    expect(bodyOf(calls[3])).toEqual({ password: "new-secret" });

    const deleter = renderWithClient(() => useDeleteAccount());
    await deleter.result.current.mutateAsync(3);
    expect(calls[4].path).toBe("/bot/admin/accounts/3");
    expect(calls[4].init?.method).toBe("DELETE");
  });
});
