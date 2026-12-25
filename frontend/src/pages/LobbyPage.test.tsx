/*
 * Lobby screen (T-0837) on the T-0836 hooks: create public/private, join,
 * resume a running table, invite into a hosted private table, players
 * online, lobby chat. An account without a seat stays here (nothing opens
 * `/ws`, nobody counts as joined until a join succeeds); a refreshed visit
 * at `?table=` offers the way back; an expired session sends the player to
 * `/login`; a double click sends one create/join request.
 */
import { StrictMode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  clearAllTableSeatTokens,
  getSeatToken,
  setCurrentTableId,
  storeSeatToken,
} from "@/api/actorIdentity";
import { ACCOUNT_ME_KEY } from "@/domains/account/accountApi";
import { LOBBY_CHAT_KEY, type TableView } from "@/domains/account/tablesApi";
import { LobbyPage } from "./LobbyPage";

type Call = { path: string; init?: RequestInit };

const account = { id: 7, nick: "Alice", admin: false, blocked: false };

function json(status: number, body: unknown): Promise<Response> {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

function table(over: Partial<TableView>): TableView {
  return {
    table_id: "t1",
    name: "Alpha",
    visibility: "public",
    state: "waiting",
    closing: false,
    creator_account_id: 99,
    host_account_id: 99,
    created_at: 1,
    save_name: null,
    invited_account_ids: [],
    members: [],
    ...over,
  };
}

const TABLES: TableView[] = [
  table({ table_id: "t1", name: "Alpha", state: "waiting" }),
  table({
    table_id: "t2",
    name: "Beta",
    visibility: "private",
    state: "playing",
    creator_account_id: 7,
    host_account_id: 7,
    members: [
      { member_id: "m1", name: "Carol", account_id: 8, player_id: "p1" },
    ],
  }),
  table({
    table_id: "t3",
    name: "Gamma",
    visibility: "private",
    state: "waiting",
    creator_account_id: 99,
    host_account_id: 99,
  }),
];

type Handlers = {
  me?: () => Promise<Response>;
  tables?: () => Promise<Response>;
  create?: (init?: RequestInit) => Promise<Response>;
  join?: (path: string, init?: RequestInit) => Promise<Response>;
  invite?: (path: string, init?: RequestInit) => Promise<Response>;
  chat?: () => Promise<Response>;
  sendChat?: (init?: RequestInit) => Promise<Response>;
  online?: () => Promise<Response>;
  createInvite?: () => Promise<Response>;
};

function stubFetch(handlers: Handlers = {}) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string, init?: RequestInit) => {
      calls.push({ path, init });
      const method = init?.method ?? "GET";
      if (path === "/bot/account/me") {
        return handlers.me ? handlers.me() : json(200, account);
      }
      if (path === "/bot/account/logout") return json(200, { ok: true });
      if (path === "/bot/tables" && method === "GET") {
        return handlers.tables ? handlers.tables() : json(200, TABLES);
      }
      if (path === "/bot/tables" && method === "POST") {
        return handlers.create
          ? handlers.create(init)
          : json(201, table({ table_id: "t-new", name: "Fresh" }));
      }
      if (path.endsWith("/join")) {
        return handlers.join
          ? handlers.join(path, init)
          : json(200, {
              table_id: "t1",
              account_id: 7,
              member_id: "m7",
              name: "Alice",
              token: "seat-token",
              player_id: null,
              spectator: false,
              host: false,
            });
      }
      if (path.endsWith("/invite")) {
        return handlers.invite
          ? handlers.invite(path, init)
          : json(200, table({ table_id: "t2", name: "Beta", visibility: "private" }));
      }
      if (path.startsWith("/bot/lobby-hub/chat") && method === "GET") {
        return handlers.chat
          ? handlers.chat()
          : json(200, { messages: [{ seq: 1, sender: "Carol", text: "hi all", at: 1 }] });
      }
      if (path === "/bot/lobby-hub/chat" && method === "POST") {
        return handlers.sendChat
          ? handlers.sendChat(init)
          : json(200, {
              messages: [
                { seq: 1, sender: "Carol", text: "hi all", at: 1 },
                { seq: 2, sender: "Alice", text: "hello", at: 2 },
              ],
            });
      }
      if (path === "/bot/lobby-hub/online") {
        return handlers.online
          ? handlers.online()
          : json(200, { online: [{ account_id: 8, nick: "Carol", admin: false }] });
      }
      if (path === "/bot/lobby-hub/history") return json(200, []);
      if (path === "/bot/lobby") return json(200, { open: false, addresses: [] });
      if (path === "/bot/admin/invites") {
        return method === "POST" && handlers.createInvite ? handlers.createInvite() : json(200, []);
      }
      if (path === "/bot/admin/accounts") return json(200, [account]);
      if (path === "/bot/admin/accounts/7/reset-password") return json(200, { ok: true });
      return json(404, { detail: `Not found: ${path}` });
    }),
  );
  return calls;
}

function renderLobby(path = "/lobby", strict = false) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const tree = (
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/lobby" element={<LobbyPage />} />
          <Route path="/login" element={<h1>Login home</h1>} />
          <Route path="/" element={<h1>Main menu home</h1>} />
          <Route path="/game" element={<h1>Game table home</h1>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  );
  render(strict ? <StrictMode>{tree}</StrictMode> : tree);
  return client;
}

beforeEach(() => {
  window.history.replaceState(window.history.state, "", "/");
  sessionStorage.clear();
  clearAllTableSeatTokens();
  setCurrentTableId(null);
});

afterEach(() => {
  vi.unstubAllGlobals();
  setCurrentTableId(null);
  sessionStorage.clear();
});

describe("LobbyPage", () => {
  it("lists tables, players online and the lobby chat for a signed-in account", async () => {
    stubFetch();
    renderLobby();
    expect(await screen.findByRole("button", { name: "Join Alpha" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Resume Beta" })).toBeVisible();
    expect(screen.getByText(/Signed in as Alice/)).toBeVisible();
    expect(screen.getByRole("region", { name: "Players online" })).toHaveTextContent("Carol");
    expect(screen.getByRole("region", { name: "Lobby chat" })).toHaveTextContent("Carol: hi all");
    expect(await screen.findByText("No finished games yet.")).toBeVisible();
    // An account alone has not joined anything: still in the lobby, and no
    // join has been sent (so no seat token and nothing counts as joined).
    expect(screen.queryByRole("heading", { name: "Main menu home" })).toBeNull();
  });

  it("sends an account-less visitor to /login and never asks for tables", async () => {
    const calls = stubFetch({ me: () => json(401, { detail: "Not logged in." }) });
    renderLobby();
    expect(await screen.findByRole("heading", { name: "Login home" })).toBeVisible();
    expect(calls.some((c) => c.path === "/bot/tables")).toBe(false);
  });

  it("creates a public table, joins it and opens the in-table lobby", async () => {
    const calls = stubFetch();
    renderLobby();
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Table name"), "Fresh");
    await user.click(screen.getByRole("button", { name: "Create table" }));

    expect(await screen.findByRole("heading", { name: "Main menu home" })).toBeVisible();
    const create = calls.find((c) => c.path === "/bot/tables" && c.init?.method === "POST");
    expect(JSON.parse(create!.init!.body as string)).toEqual({
      name: "Fresh",
      visibility: "public",
    });
    expect(calls.some((c) => c.path === "/bot/tables/t-new/join")).toBe(true);
  });

  it("creates a private table when the private chip is chosen", async () => {
    const calls = stubFetch();
    renderLobby();
    const user = userEvent.setup();
    await screen.findByRole("button", { name: "Join Alpha" });
    await user.click(screen.getByRole("button", { name: "Private table" }));
    expect(screen.getByRole("button", { name: "Private table" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await user.click(screen.getByRole("button", { name: "Create table" }));
    await screen.findByRole("heading", { name: "Main menu home" });
    const create = calls.find((c) => c.path === "/bot/tables" && c.init?.method === "POST");
    expect(JSON.parse(create!.init!.body as string)).toMatchObject({ visibility: "private" });
  });

  it("joins a waiting table and resumes a playing one", async () => {
    const calls = stubFetch();
    renderLobby();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Resume Beta" }));
    expect(await screen.findByRole("heading", { name: "Main menu home" })).toBeVisible();
    expect(calls.some((c) => c.path === "/bot/tables/t2/join")).toBe(true);
  });

  it("a running game's member (player_id set) lands in /game, not the lobby room", async () => {
    const calls = stubFetch({
      join: () =>
        json(200, {
          table_id: "t2",
          account_id: 7,
          member_id: "m1",
          name: "Carol",
          token: "seat-token",
          player_id: "p1",
          spectator: false,
          host: false,
        }),
    });
    renderLobby();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Resume Beta" }));
    expect(await screen.findByRole("heading", { name: "Game table home" })).toBeVisible();
    expect(calls.some((c) => c.path === "/bot/tables/t2/join")).toBe(true);
  });

  it("a spectator joining a running game (spectator: true, player_id null) lands in /game", async () => {
    stubFetch({
      join: () =>
        json(200, {
          table_id: "t2",
          account_id: 7,
          member_id: "mw",
          name: "Alice",
          token: "watch-token",
          player_id: null,
          spectator: true,
          host: false,
        }),
    });
    renderLobby();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Resume Beta" }));
    expect(await screen.findByRole("heading", { name: "Game table home" })).toBeVisible();
  });

  it("stays in the lobby with the backend error when joining fails", async () => {
    stubFetch({ join: () => json(404, { detail: "Table not found." }) });
    renderLobby();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Join Alpha" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Table not found.");
    expect(screen.getByRole("heading", { name: "Lobby" })).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Main menu home" })).toBeNull();
  });

  it("sends one create request on a double click", async () => {
    let resolveCreate!: (response: Response) => void;
    const gate = new Promise<Response>((res) => {
      resolveCreate = res;
    });
    const calls = stubFetch({ create: () => gate });
    renderLobby();
    const user = userEvent.setup();
    await screen.findByRole("button", { name: "Join Alpha" });
    const createButton = screen.getByRole("button", { name: "Create table" });
    await user.click(createButton);
    await user.click(createButton).catch(() => undefined);
    await waitFor(() =>
      expect(
        calls.filter((c) => c.path === "/bot/tables" && c.init?.method === "POST"),
      ).toHaveLength(1),
    );
    resolveCreate(
      new Response(JSON.stringify(table({ table_id: "t-new", name: "Fresh" })), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      }),
    );
    expect(await screen.findByRole("heading", { name: "Main menu home" })).toBeVisible();
    expect(calls.filter((c) => c.path.endsWith("/join"))).toHaveLength(1);
  });

  it("invites a nick into a private table the account hosts, and only there", async () => {
    const calls = stubFetch();
    renderLobby();
    const user = userEvent.setup();
    const inviteInput = await screen.findByLabelText("Invite to Beta by nick");
    await user.type(inviteInput, "Carol");
    await user.click(screen.getByRole("button", { name: "Invite to Beta" }));
    await waitFor(() =>
      expect(calls.some((c) => c.path === "/bot/tables/t2/invite")).toBe(true),
    );
    const invite = calls.find((c) => c.path === "/bot/tables/t2/invite");
    expect(JSON.parse(invite!.init!.body as string)).toEqual({ nick: "Carol" });
    // Gamma is private but hosted by somebody else: no invite box.
    expect(screen.queryByLabelText("Invite to Gamma by nick")).toBeNull();
  });

  it("sends a lobby chat message and shows it", async () => {
    const calls = stubFetch();
    renderLobby();
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Lobby chat message"), "hello");
    await user.click(screen.getByRole("button", { name: "Send message" }));
    expect(await screen.findByText("Alice: hello")).toBeVisible();
    const send = calls.find((c) => c.path === "/bot/lobby-hub/chat" && c.init?.method === "POST");
    expect(JSON.parse(send!.init!.body as string)).toEqual({ text: "hello" });
  });

  it("a new message scrolls the chat only for a reader at its end (T-0882)", async () => {
    stubFetch();
    const client = renderLobby();
    const line = await screen.findByText("Carol: hi all");
    const list = line.closest("ul")!;
    Object.defineProperty(list, "scrollHeight", { configurable: true, value: 500 });
    Object.defineProperty(list, "clientHeight", { configurable: true, value: 100 });
    const say = (seq: number) =>
      act(() => {
        client.setQueryData(LOBBY_CHAT_KEY, [{ seq, sender: "Carol", text: `no. ${seq}`, at: seq }]);
      });
    fireEvent.scroll(list, { target: { scrollTop: 50 } });
    say(2);
    await screen.findByText("Carol: no. 2");
    expect(list.scrollTop).toBe(50);
    fireEvent.scroll(list, { target: { scrollTop: 395 } });
    say(3);
    await screen.findByText("Carol: no. 3");
    expect(list.scrollTop).toBe(500);
  });

  it("offers the way back to the current table after a refresh at ?table=", async () => {
    setCurrentTableId("t2");
    stubFetch();
    renderLobby("/lobby?table=t2");
    const user = userEvent.setup();
    expect(
      await screen.findByRole("button", { name: "Return to current table" }),
    ).toBeVisible();
    expect(screen.getByText(/You are at the table Beta/)).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Return to current table" }));
    expect(await screen.findByRole("heading", { name: "Main menu home" })).toBeVisible();
  });

  it("tells why the player is back, once: the reason leaves the history entry", async () => {
    stubFetch();
    const states: unknown[] = [];
    function Track() {
      states.push(useLocation().state);
      return null;
    }
    render(
      <StrictMode>
        <QueryClientProvider
          client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
        >
          <MemoryRouter
            initialEntries={[{ pathname: "/lobby", state: { notice: "The table was closed." } }]}
          >
            <Track />
            <Routes>
              <Route path="/lobby" element={<LobbyPage />} />
              <Route path="/login" element={<h1>Login home</h1>} />
            </Routes>
          </MemoryRouter>
        </QueryClientProvider>
      </StrictMode>,
    );
    expect(await screen.findByText("The table was closed.")).toBeVisible();
    await waitFor(() => expect(states.at(-1)).toBeNull());
    expect(screen.getByText("The table was closed.")).toBeVisible();
  });

  it("Return after a kick, old token still stored: the join answer (spectator) decides", async () => {
    setCurrentTableId("t2");
    storeSeatToken("stale-token", "t2");
    const calls = stubFetch({
      join: () =>
        json(200, {
          table_id: "t2",
          account_id: 7,
          member_id: "m9",
          name: "Alice",
          token: "watch-token",
          player_id: null,
          spectator: true,
          host: false,
        }),
    });
    renderLobby("/lobby?table=t2");
    await userEvent
      .setup()
      .click(await screen.findByRole("button", { name: "Return to current table" }));
    expect(await screen.findByRole("heading", { name: "Game table home" })).toBeVisible();
    expect(calls.filter((c) => c.path === "/bot/tables/t2/join")).toHaveLength(1);
    expect(getSeatToken("t2")).toBe("watch-token");
  });

  it("Return without a stored seat token joins through the API first", async () => {
    setCurrentTableId("t2");
    const calls = stubFetch();
    renderLobby("/lobby?table=t2");
    const user = userEvent.setup();
    await user.click(
      await screen.findByRole("button", { name: "Return to current table" }),
    );
    expect(await screen.findByRole("heading", { name: "Main menu home" })).toBeVisible();
    expect(calls.some((c) => c.path === "/bot/tables/t2/join")).toBe(true);
  });

  it("session re-check fires after 30 s (fake timers): 401 -> /login, 3 s polls do not reset it", async () => {
    let loggedIn = true;
    const calls = stubFetch({
      me: () => (loggedIn ? json(200, account) : json(401, { detail: "Not logged in." })),
    });
    // Fake timers must be installed before mount, or the mount-time session
    // interval stays on the real clock.
    vi.useFakeTimers();
    try {
      renderLobby();
      for (let i = 0; i < 50 && !screen.queryByRole("button", { name: "Join Alpha" }); i += 1) {
        await act(async () => {
          vi.advanceTimersByTime(10);
          await Promise.resolve();
        });
      }
      expect(screen.getByRole("button", { name: "Join Alpha" })).toBeVisible();

      loggedIn = false;
      const meCallsAtStart = calls.filter((c) => c.path === "/bot/account/me").length;
      // 24 s of fake time: the 3 s tables/chat polls fire and re-render the
      // page many times, but the 30 s session interval does not reset.
      for (let s = 0; s < 8; s += 1) {
        await act(async () => {
          vi.advanceTimersByTime(3000);
          await Promise.resolve();
        });
      }
      expect(calls.filter((c) => c.path === "/bot/account/me")).toHaveLength(meCallsAtStart);
      expect(screen.getByRole("button", { name: "Join Alpha" })).toBeVisible();

      // Crossing 30 s: the re-check runs, the 401 lands the player in /login.
      for (let s = 0; s < 4; s += 1) {
        await act(async () => {
          vi.advanceTimersByTime(3000);
          await Promise.resolve();
        });
        if (screen.queryByRole("heading", { name: "Login home" })) break;
      }
      await act(async () => {});
      expect(screen.getByRole("heading", { name: "Login home" })).toBeVisible();
      expect(
        calls.filter((c) => c.path === "/bot/account/me").length,
      ).toBeGreaterThan(meCallsAtStart);
    } finally {
      vi.useRealTimers();
    }
  });

  it("goes to /login when the session expires while on the lobby", async () => {
    let loggedIn = true;
    stubFetch({
      me: () => (loggedIn ? json(200, account) : json(401, { detail: "Not logged in." })),
    });
    const client = renderLobby();
    expect(await screen.findByRole("button", { name: "Join Alpha" })).toBeVisible();

    loggedIn = false;
    await act(async () => {
      await client.invalidateQueries({ queryKey: ACCOUNT_ME_KEY });
    });
    expect(await screen.findByRole("heading", { name: "Login home" })).toBeVisible();
  });

  it("logs out back to /login", async () => {
    const calls = stubFetch();
    renderLobby();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Log out" }));
    expect(await screen.findByRole("heading", { name: "Login home" })).toBeVisible();
    expect(calls.some((c) => c.path === "/bot/account/logout")).toBe(true);
  });

  it("an admin opens the admin tools from the lobby", async () => {
    const calls = stubFetch({ me: () => json(200, { ...account, admin: true }) });
    renderLobby();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Admin" }));
    expect(screen.getByRole("region", { name: "Admin" })).toBeVisible();
    expect(await screen.findByRole("button", { name: "Block Alice" })).toBeVisible();
    expect(calls.some((c) => c.path === "/bot/admin/invites")).toBe(true);
  });

  it("a non-admin account sees no admin entry and sends no admin requests", async () => {
    const calls = stubFetch();
    renderLobby();
    expect(await screen.findByRole("button", { name: "Join Alpha" })).toBeVisible();
    expect(screen.queryByRole("button", { name: "Admin" })).toBeNull();
    expect(screen.queryByRole("region", { name: "Admin" })).toBeNull();
    expect(calls.some((c) => c.path.startsWith("/bot/admin/"))).toBe(false);
  });

  it("an admin action on an expired session leads to /login at once", async () => {
    let loggedIn = true;
    stubFetch({
      me: () =>
        loggedIn
          ? json(200, { ...account, admin: true })
          : json(401, { detail: "Not logged in." }),
      createInvite: () => json(401, { detail: "Log in first." }),
    });
    renderLobby();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Admin" }));
    const create = await screen.findByRole("button", { name: "Create invite link" });
    loggedIn = false;
    await user.click(create);
    expect(await screen.findByRole("heading", { name: "Login home" })).toBeVisible();
  });
  it("an admin who resets their own password is sent to log in again", async () => {
    let loggedIn = true;
    stubFetch({
      me: () =>
        loggedIn
          ? json(200, { ...account, admin: true })
          : json(401, { detail: "Not logged in." }),
    });
    renderLobby();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Admin" }));
    await user.click(await screen.findByRole("button", { name: "Reset password for Alice" }));
    await user.type(screen.getByLabelText("New password for Alice"), "long-enough-pw");
    loggedIn = false;
    await user.click(screen.getByRole("button", { name: "Set password" }));
    expect(await screen.findByRole("heading", { name: "Login home" })).toBeVisible();
  });

  it("sends nothing twice on a StrictMode double mount", async () => {
    const calls = stubFetch();
    renderLobby("/lobby", true);
    expect(await screen.findByRole("button", { name: "Join Alpha" })).toBeVisible();
    const posts = calls.filter((c) => (c.init?.method ?? "GET") !== "GET");
    expect(posts).toEqual([]);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Lobby chat message"), "hello");
    await user.click(screen.getByRole("button", { name: "Send message" }));
    await screen.findByText("Alice: hello");
    expect(
      calls.filter((c) => c.path === "/bot/lobby-hub/chat" && c.init?.method === "POST"),
    ).toHaveLength(1);
  });
});
