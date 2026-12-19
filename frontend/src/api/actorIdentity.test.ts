/*
 * Testy tożsamości aktora (RULES.md 44.1a): nagłówek tylko do backendu, `?seat=` pamiętane w karcie.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fetchJson } from "./fetchJson";
import {
  ACTOR_HEADER,
  installActorIdentity,
  readActingSeat,
  readSeatToken,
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
