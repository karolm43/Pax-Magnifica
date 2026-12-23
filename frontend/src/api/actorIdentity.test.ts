/*
 * Testy tożsamości aktora (RULES.md 44.1a): nagłówek tylko do backendu, `?seat=` pamiętane w karcie.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fetchJson } from "./fetchJson";
import {
  ACTOR_HEADER,
  TABLE_HEADER,
  backendSocketUrl,
  claimTableSeatTokens,
  clearAllTableSeatTokens,
  clearSeatToken,
  getCurrentTableId,
  getSeatToken,
  installActorIdentity,
  readActingSeat,
  readCurrentTableId,
  readSeatToken,
  setCurrentTableId,
  storeSeatToken,
  subscribeIdentityChange,
  withActorHeader,
} from "./actorIdentity";

const sendAutoReport = vi.hoisted(() => vi.fn());
vi.mock("@/domains/bug-report/autoReport", () => ({ sendAutoReport }));

function headerOf(init: RequestInit | undefined): string | null {
  return new Headers(init?.headers).get(ACTOR_HEADER);
}

describe("actorIdentity", () => {
  beforeEach(() => sessionStorage.clear());

  it("bez miejsca nie dokłada nagłówka (tryb lokalny)", () => {
    const init = { method: "POST" };
    expect(withActorHeader("/bot/turn/pass", init, null)).toBe(init);
  });

  it("dokłada nagłówek do backendu i zachowuje istniejące nagłówki", () => {
    const init = withActorHeader(
      "/bot/turn/pass",
      { method: "POST", headers: { "Content-Type": "application/json" } },
      "p2",
    );
    expect(headerOf(init)).toBe("p2");
    expect(new Headers(init?.headers).get("Content-Type")).toBe("application/json");
    expect(init?.method).toBe("POST");
  });

  it("nie dokłada nagłówka do zasobów spoza backendu (CDN)", () => {
    expect(headerOf(withActorHeader("https://cdn.example.com/a.png", undefined, "p2"))).toBeNull();
    expect(headerOf(withActorHeader("/static/a.png", undefined, "p2"))).toBeNull();
  });

  it("?seat= zapamiętuje miejsce, puste ?seat= je czyści", () => {
    expect(readActingSeat("?seat=p3")).toBe("p3");
    expect(readActingSeat("")).toBe("p3");
    expect(readActingSeat("?seat=")).toBeNull();
    expect(readActingSeat("")).toBeNull();
  });
});

describe("token miejsca (gra sieciowa, RULES.md 44.2)", () => {
  beforeEach(() => sessionStorage.clear());

  it("?token= trafia do nagłówka X-Seat-Token (bez X-Actor-Id)", () => {
    const init = withActorHeader("/bot/state", undefined, null, "tok123");
    expect(new Headers(init?.headers).get("X-Seat-Token")).toBe("tok123");
    expect(headerOf(init)).toBeNull();
  });

  it("token pamiętany w karcie, puste ?token= czyści", () => {
    expect(readSeatToken("?token=abc")).toBe("abc");
    expect(readSeatToken("")).toBe("abc");
    expect(readSeatToken("?token=")).toBeNull();
  });
});

describe("automatic server-5xx reports (T-0746)", () => {
  const originalFetch = window.fetch;

  function stubUnderlyingFetch(makeResponse: () => Response) {
    const underlying = vi.fn(
      (_input: RequestInfo | URL, _init?: RequestInit): Promise<Response> =>
        Promise.resolve(makeResponse()),
    );
    window.fetch = underlying;
    installActorIdentity();
    return underlying;
  }

  beforeEach(() => {
    sessionStorage.clear();
    sendAutoReport.mockClear();
  });

  afterEach(() => {
    window.fetch = originalFetch;
  });

  it("a 5xx from a direct fetch() call reports once", async () => {
    stubUnderlyingFetch(() => new Response("", { status: 503 }));
    const response = await fetch("/bot/api/public/game/local/web-data");
    expect(response.status).toBe(503);
    expect(sendAutoReport).toHaveBeenCalledTimes(1);
    expect(sendAutoReport).toHaveBeenCalledWith(
      "server-5xx",
      "GET /bot/api/public/game/local/web-data 503",
    );
  });

  it("a 5xx through fetchJson still reports exactly once (no double hook)", async () => {
    stubUnderlyingFetch(() => new Response("", { status: 500 }));
    await expect(
      fetchJson("/bot/state?seat=p2", "state", { init: { method: "post" } }),
    ).rejects.toThrow();
    expect(sendAutoReport).toHaveBeenCalledTimes(1);
    expect(sendAutoReport).toHaveBeenCalledWith("server-5xx", "POST /bot/state 500");
  });

  it("never reports 4xx refusals from a direct fetch() call", async () => {
    stubUnderlyingFetch(() => new Response('{"detail":"nope"}', { status: 422 }));
    const response = await fetch("/bot/state", { method: "POST" });
    expect(response.status).toBe(422);
    expect(sendAutoReport).not.toHaveBeenCalled();
  });

  it("never reports the bug-report request itself (no loop)", async () => {
    stubUnderlyingFetch(() => new Response("", { status: 500 }));
    await fetch("/bot/bug-report", { method: "POST" });
    await fetch("/bug-report", { method: "POST" });
    expect(sendAutoReport).not.toHaveBeenCalled();
  });
});

describe("table id (T-0836): X-Table-Id, ?table=, per-table tokens", () => {
  const originalFetch = window.fetch;

  function resetIdentityState() {
    window.history.replaceState(window.history.state, "", "/");
    sessionStorage.clear();
    clearAllTableSeatTokens();
    setCurrentTableId(null);
    clearSeatToken();
  }

  beforeEach(() => {
    sendAutoReport.mockClear();
    resetIdentityState();
  });

  afterEach(() => {
    window.fetch = originalFetch;
    resetIdentityState();
  });

  it("adds X-Table-Id to backend URLs only when a table is selected", () => {
    const withTable = withActorHeader("/bot/state", undefined, null, null, "tbl1");
    expect(new Headers(withTable?.headers).get(TABLE_HEADER)).toBe("tbl1");
    // No credentials override: same-origin requests already send cookies.
    expect(withTable?.credentials).toBeUndefined();

    const init = { method: "POST" };
    // No table = exactly the old behaviour: the init object is untouched.
    expect(withActorHeader("/bot/turn/pass", init, "p2")).not.toBe(init); // seat still applies
    expect(withActorHeader("/bot/turn/pass", init, null, null, null)).toBe(init);
    // Not a backend URL: no table header either.
    expect(withActorHeader("/static/a.png", undefined, null, null, "tbl1")).toBeUndefined();
    const cdnHeaders = new Headers(
      withActorHeader("https://cdn.example.com/a.png", undefined, null, "tok", "tbl1")?.headers,
    );
    expect(cdnHeaders.get(TABLE_HEADER)).toBeNull();
    expect(cdnHeaders.get("X-Seat-Token")).toBeNull();
  });

  it("?table= is remembered, empty ?table= clears it (refresh lands at the same table)", () => {
    expect(readCurrentTableId("?table=tbl9")).toBe("tbl9");
    expect(getCurrentTableId()).toBe("tbl9");
    expect(readCurrentTableId("")).toBe("tbl9");
    expect(readCurrentTableId("?table=")).toBeNull();
    expect(getCurrentTableId()).toBeNull();
    expect(readCurrentTableId("")).toBeNull();
  });

  it("setCurrentTableId writes ?table= into the URL and removing it clears the param", () => {
    setCurrentTableId("t a&b");
    expect(new URLSearchParams(window.location.search).get("table")).toBe("t a&b");
    setCurrentTableId(null);
    expect(new URLSearchParams(window.location.search).has("table")).toBe(false);
  });

  it("seat tokens are kept per table and never sent to another table", () => {
    expect(readSeatToken("?table=t1&token=tokA")).toBe("tokA");
    expect(getSeatToken()).toBe("tokA");
    expect(getSeatToken("t1")).toBe("tokA");
    expect(getSeatToken("t2")).toBeNull();

    // Switching tables must not carry t1's token over.
    expect(readSeatToken("?table=t2")).toBeNull();
    expect(getSeatToken()).toBeNull();
    expect(getCurrentTableId()).toBe("t2");

    // Storing for t2 while at t1 does not clobber the current token either.
    readCurrentTableId("?table=t1");
    storeSeatToken("tokB", "t2");
    expect(getSeatToken()).toBe("tokA");
    expect(getSeatToken("t2")).toBe("tokB");

    // Clearing t2 leaves t1 untouched.
    clearSeatToken("t2");
    expect(getSeatToken("t2")).toBeNull();
    expect(getSeatToken()).toBe("tokA");
  });

  it("without a table the old sessionStorage seat token behaves exactly as before", () => {
    expect(readSeatToken("?token=abc")).toBe("abc");
    expect(sessionStorage.getItem("custodian.token")).toBe("abc");
    expect(readSeatToken("")).toBe("abc");
    storeSeatToken("def");
    expect(getSeatToken()).toBe("def");
    clearSeatToken();
    expect(getSeatToken()).toBeNull();
    expect(sessionStorage.getItem("custodian.token")).toBeNull();
  });

  it("backendSocketUrl carries the table (URL-encoded) only when one is selected", () => {
    expect(backendSocketUrl()).toContain("/ws");
    expect(backendSocketUrl()).not.toContain("table=");

    setCurrentTableId("a b&c");
    storeSeatToken("tok/+=?");
    const url = new URL(backendSocketUrl());
    expect(url.pathname).toBe("/bot/ws");
    expect(url.searchParams.get("table")).toBe("a b&c");
    expect(url.searchParams.get("token")).toBe("tok/+=?");
    expect([...url.searchParams.keys()].sort()).toEqual(["table", "token"]);

    setCurrentTableId(null);
    clearSeatToken();
    expect(backendSocketUrl()).not.toContain("table=");
  });

  it("setCurrentTableId keeps the other query params and the hash", () => {
    window.history.replaceState(window.history.state, "", "/game?seat=p2&x=1#frag");
    setCurrentTableId("tbl1");
    const url = new URL(window.location.href);
    expect(url.pathname).toBe("/game");
    expect(url.searchParams.get("seat")).toBe("p2");
    expect(url.searchParams.get("x")).toBe("1");
    expect(url.searchParams.get("table")).toBe("tbl1");
    expect(url.hash).toBe("#frag");

    setCurrentTableId(null);
    const cleared = new URL(window.location.href);
    expect(cleared.searchParams.get("seat")).toBe("p2");
    expect(cleared.searchParams.has("table")).toBe(false);
    expect(cleared.hash).toBe("#frag");
  });

  it("?token= without ?table= lands in the no-table bucket and drops the remembered table", () => {
    setCurrentTableId("t1");
    storeSeatToken("tokA");
    expect(readSeatToken("?token=plainTok")).toBe("plainTok");
    expect(getCurrentTableId()).toBeNull();
    expect(getSeatToken()).toBe("plainTok");
    expect(sessionStorage.getItem("custodian.token")).toBe("plainTok");
    // The t1 bucket itself survives — it is just no longer current/remembered.
    expect(getSeatToken("t1")).toBe("tokA");
    expect(readCurrentTableId("")).toBeNull();
  });

  it("when sessionStorage throws, a table switch never carries the previous table's token", () => {
    setCurrentTableId("tA");
    storeSeatToken("tokA");
    storeSeatToken("tokB", "tB");

    const setSpy = vi
      .spyOn(Storage.prototype, "setItem")
      .mockImplementation(() => { throw new Error("denied"); });
    const getSpy = vi
      .spyOn(Storage.prototype, "getItem")
      .mockImplementation(() => { throw new Error("denied"); });
    const removeSpy = vi
      .spyOn(Storage.prototype, "removeItem")
      .mockImplementation(() => { throw new Error("denied"); });
    try {
      setCurrentTableId("tB");
      expect(getSeatToken()).toBe("tokB");
      setCurrentTableId("tA");
      expect(getSeatToken()).toBe("tokA");
      setCurrentTableId(null);
      expect(getSeatToken()).toBeNull();
      storeSeatToken("tokPlain");
      setCurrentTableId("tA");
      expect(getSeatToken()).toBe("tokA");
      setCurrentTableId(null);
      expect(getSeatToken()).toBe("tokPlain");
    } finally {
      setSpy.mockRestore();
      getSpy.mockRestore();
      removeSpy.mockRestore();
    }
  });

  it("subscribers hear about current table/token changes only (not other tables')", () => {
    const listener = vi.fn();
    const unsubscribe = subscribeIdentityChange(listener);

    storeSeatToken("tokOther", "other-table");
    expect(listener).not.toHaveBeenCalled();

    storeSeatToken("tokPlain");
    expect(listener).toHaveBeenCalledTimes(1);

    setCurrentTableId("t1");
    expect(listener).toHaveBeenCalledTimes(2);

    unsubscribe();
    storeSeatToken("tokX");
    expect(listener).toHaveBeenCalledTimes(2);
  });

  it("claimTableSeatTokens keeps the owner's tables and drops them for another account", () => {
    storeSeatToken("plainTok");
    storeSeatToken("tokA", "tA");
    setCurrentTableId("tA");

    expect(claimTableSeatTokens(3)).toBe(false); // no owner yet: adopted
    expect(claimTableSeatTokens(3)).toBe(false);
    expect(getSeatToken()).toBe("tokA");

    expect(claimTableSeatTokens(4)).toBe(true);
    expect(getSeatToken("tA")).toBeNull();
    expect(getCurrentTableId()).toBeNull();
    expect(getSeatToken()).toBe("plainTok");
    // Account 4 is the owner now.
    storeSeatToken("tokB", "tB");
    expect(claimTableSeatTokens(4)).toBe(false);
    expect(getSeatToken("tB")).toBe("tokB");
  });

  it("clearAllTableSeatTokens drops every table bucket and the current table, keeps the plain token", () => {
    storeSeatToken("plainTok");
    storeSeatToken("tokA", "tA");
    storeSeatToken("tokB", "tB");
    setCurrentTableId("tA");
    expect(getSeatToken()).toBe("tokA");

    clearAllTableSeatTokens();
    expect(getCurrentTableId()).toBeNull();
    expect(new URLSearchParams(window.location.search).has("table")).toBe(false);
    expect(getSeatToken("tA")).toBeNull();
    expect(getSeatToken("tB")).toBeNull();
    expect(getSeatToken()).toBe("plainTok");
    expect(sessionStorage.getItem("custodian.token")).toBe("plainTok");
  });
});
