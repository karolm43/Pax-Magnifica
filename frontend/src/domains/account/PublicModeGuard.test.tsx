/*
 * Public-mode gate (T-0837): local mode (no `public` flag) renders children
 * and never asks for the account; public mode sends an account-less visitor
 * without a game token to `/login`, and lets account holders, the host-token
 * link and seated players through.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { installActorIdentity, setCurrentTableId } from "@/api/actorIdentity";
import { ACCOUNT_ME_KEY } from "./accountApi";
import { PublicModeGuard } from "./PublicModeGuard";

type Call = { path: string; init?: RequestInit };

function json(body: unknown): Promise<Response> {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

function stubFetch(me: Record<string, unknown>, account: Record<string, unknown> | null) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string, init?: RequestInit) => {
      calls.push({ path, init });
      if (path === "/bot/network/me") return json(me);
      if (path === "/bot/account/me") {
        return account
          ? json(account)
          : Promise.resolve(
              new Response(JSON.stringify({ detail: "Not logged in." }), {
                status: 401,
                headers: { "Content-Type": "application/json" },
              }),
            );
      }
      return json({});
    }),
  );
  return calls;
}

function renderGuarded() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/game"]}>
        <Routes>
          <Route
            path="/game"
            element={
              <PublicModeGuard>
                <h1>Game table</h1>
              </PublicModeGuard>
            }
          />
          <Route path="/login" element={<h1>Login home</h1>} />
          <Route path="/lobby" element={<h1>Lobby home</h1>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return client;
}

/** The account answer is in: neither the first render (mode unknown, children shown) nor the
 *  loading placeholder counts any more. */
async function accountSettled(client: QueryClient) {
  await waitFor(() => {
    const state = client.getQueryState(ACCOUNT_ME_KEY);
    expect(state?.status).toBe("success");
    expect(state?.fetchStatus).toBe("idle");
  });
}

const localMe = { network: false, authenticated: true, player_id: null, host: true };
const publicMe = {
  network: true,
  authenticated: false,
  player_id: null,
  host: false,
  public: true,
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("PublicModeGuard", () => {
  it("backend not answering yet: renders the children, no loading wall (local start order)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise<never>(() => undefined)),
    );
    renderGuarded();
    expect(await screen.findByRole("heading", { name: "Game table" })).toBeVisible();
  });

  it("backend error: renders the children as before the ticket, no error replacement", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        Promise.resolve(
          new Response(JSON.stringify({ detail: "boom" }), {
            status: 500,
            headers: { "Content-Type": "application/json" },
          }),
        ),
      ),
    );
    renderGuarded();
    expect(await screen.findByRole("heading", { name: "Game table" })).toBeVisible();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("local mode: renders the game and never asks for the account", async () => {
    const calls = stubFetch(localMe, null);
    renderGuarded();
    expect(await screen.findByRole("heading", { name: "Game table" })).toBeVisible();
    expect(calls.some((c) => c.path === "/bot/account/me")).toBe(false);
  });

  it("public mode without an account or game token: sends the visitor to /login", async () => {
    stubFetch(publicMe, null);
    renderGuarded();
    expect(await screen.findByRole("heading", { name: "Login home" })).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Game table" })).toBeNull();
  });

  it("public mode known but account still loading: shows the placeholder, not the game", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string) =>
        path === "/bot/network/me"
          ? json(publicMe)
          : new Promise<Response>(() => undefined),
      ),
    );
    renderGuarded();
    expect(await screen.findByRole("status")).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Game table" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Login home" })).toBeNull();
  });

  it("public mode with an account: renders the game", async () => {
    stubFetch(publicMe, { id: 1, nick: "Alice", admin: false, blocked: false });
    renderGuarded();
    expect(await screen.findByRole("heading", { name: "Game table" })).toBeVisible();
  });

  it("public mode on the host-token link (no account): renders the game", async () => {
    stubFetch({ ...publicMe, authenticated: true, host: true }, null);
    renderGuarded();
    expect(await screen.findByRole("heading", { name: "Game table" })).toBeVisible();
  });

  it("public mode with a seat but an expired account cookie: renders the game", async () => {
    stubFetch({ ...publicMe, authenticated: true, player_id: "p2" }, null);
    renderGuarded();
    expect(await screen.findByRole("heading", { name: "Game table" })).toBeVisible();
  });

  it("public mode, lobby member before the start (authenticated, no seat, no account): renders", async () => {
    stubFetch(
      { ...publicMe, authenticated: true, player_id: null, host: false, member_id: "m1" },
      null,
    );
    await accountSettled(renderGuarded());
    expect(await screen.findByRole("heading", { name: "Game table" })).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Login home" })).toBeNull();
  });

  it("public mode, spectator without an account: renders", async () => {
    stubFetch(
      { ...publicMe, authenticated: true, player_id: null, spectator: true },
      null,
    );
    await accountSettled(renderGuarded());
    expect(await screen.findByRole("heading", { name: "Game table" })).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Login home" })).toBeNull();
  });

  describe("link to a table that does not exist", () => {
    const originalFetch = window.fetch;
    afterEach(() => {
      window.fetch = originalFetch;
      setCurrentTableId(null);
      sessionStorage.clear();
    });

    it.each([
      ["account holder", { id: 1, nick: "Alice", admin: false, blocked: false }, 404, "Lobby home"],
      ["anonymous visitor", null, 401, "Login home"],
    ])("%s lands on the page that has a way on", async (_who, account, status, destination) => {
      window.history.replaceState(null, "", "/game?table=gone");
      stubFetch({ ...publicMe, account: account !== null }, account);
      const answer = window.fetch;
      window.fetch = ((path: string, init?: RequestInit) =>
        path === "/bot/network/me" && new Headers(init?.headers).has("X-Table-Id")
          ? Promise.resolve(
              new Response(JSON.stringify({ detail: "Unknown table." }), { status }),
            )
          : answer(path, init)) as typeof fetch;
      installActorIdentity();
      renderGuarded();
      expect(await screen.findByRole("heading", { name: destination })).toBeVisible();
    });
  });

  it("public mode, account check fails (500) for a visitor without a game token: /login", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string) =>
        path === "/bot/network/me"
          ? json(publicMe)
          : Promise.resolve(
              new Response(JSON.stringify({ detail: "boom" }), {
                status: 500,
                headers: { "Content-Type": "application/json" },
              }),
            ),
      ),
    );
    renderGuarded();
    expect(await screen.findByRole("heading", { name: "Login home" })).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Game table" })).toBeNull();
  });

  it("public mode, account check fails but a game token exists: renders", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string) =>
        path === "/bot/network/me"
          ? json({ ...publicMe, authenticated: true, player_id: "p2" })
          : Promise.resolve(
              new Response(JSON.stringify({ detail: "boom" }), {
                status: 500,
                headers: { "Content-Type": "application/json" },
              }),
            ),
      ),
    );
    renderGuarded();
    expect(await screen.findByRole("heading", { name: "Game table" })).toBeVisible();
  });
});
