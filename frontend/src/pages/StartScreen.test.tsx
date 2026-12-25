/*
 * Leaving the in-table lobby (T-0837 attempt 2): in public mode "Leave
 * lobby" leaves the current table via the tables API and lands in `/lobby`
 * — it never closes the table for the others. Local mode keeps the old
 * behaviour (the host closes the lobby). The setup wizard itself is stubbed
 * to a button that calls the same `onExit` the real wizard wires to
 * `leaveLobby`, so this test pins StartScreen's routing, not the wizard.
 */
import { StrictMode } from "react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import {
  BrowserRouter,
  MemoryRouter,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import {
  clearAllTableSeatTokens,
  getCurrentTableId,
  getSeatToken,
  installActorIdentity,
  setCurrentTableId,
  storeSeatToken,
} from "@/api/actorIdentity";
import { NETWORK_ME_KEY, type NetworkMe } from "@/domains/network/useNetworkMe";
import { LOBBY_KEY, SAVES_KEY } from "@/domains/network/useLobby";
import { usePersistentGameTabs } from "@/domains/tabs/hooks/usePersistentGameTabs";
import Logo from "@/shared/ui/Logo";

vi.mock("@/domains/setup/SetupWizard", async () => {
  const { useNavigate } = await import("react-router-dom");
  function SetupWizardStub({
    onExit,
    live,
  }: {
    onExit: () => void;
    live: boolean;
  }) {
    const navigate = useNavigate();
    return (
      <>
        <button type="button" data-live={live} onClick={onExit}>
          Exit setup stub
        </button>
        <button type="button" onClick={() => navigate("/game")}>
          Start game stub
        </button>
      </>
    );
  }
  return { default: SetupWizardStub };
});

vi.mock("@/shared/audio/MenuMusic", () => ({ MenuMusic: () => null }));

// The game-screen preload (T-0924) is pinned by StartScreen.preload.test; here we
// only check that the room starts it and cancels it, with the room element itself.
const preload = vi.hoisted(() => ({
  calls: [] as { root: Element | null }[],
  cancel: vi.fn(),
}));
vi.mock("./StartScreen.preload", () => ({
  preloadGameScreen: (root: Element | null) => {
    preload.calls.push({ root });
    return preload.cancel;
  },
}));

// The boot intro gates its children behind a timed sequence; it is not what
// this test pins.
vi.mock("./home/BootOpening", () => ({
  default: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));

import { PublicModeGuard } from "@/domains/account/PublicModeGuard";
import LobbyPage from "./LobbyPage";
import LoginPage from "./LoginPage";
import StartScreen from "./StartScreen";

type Call = { path: string; init?: RequestInit };

function json(status: number, body: unknown): Promise<Response> {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

/** A waiting lobby view where the caller is member `m1` (real wire shape). */
const waitingLobby = {
  open: true,
  name: "Table lobby",
  host_name: "Alice",
  listed: true,
  members: [{ member_id: "m1", name: "Alice", player_id: null }],
  game_started: false,
  addresses: [],
  save_name: null,
  you: "m1",
};

/** What `/bot/network/me` answers: the identity the test rendered with; `null` = HTTP 500. */
let serverMe: unknown = {};

function stubFetch(
  lobby: Record<string, unknown> | (() => Promise<Response>) = waitingLobby,
  opts: { lobbyPending?: boolean } = {},
) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string, init?: RequestInit) => {
      calls.push({ path, init });
      if (path === "/bot/tables/t1/leave") return json(200, { left: true });
      if (path === "/bot/lobby/close") return json(200, { ok: true });
      if (path === "/bot/lobby") {
        if (opts.lobbyPending) return new Promise<Response>(() => undefined);
        return typeof lobby === "function" ? lobby() : json(200, lobby);
      }
      if (path === "/bot/network/me") {
        return serverMe === null ? json(500, { detail: "boom" }) : json(200, serverMe);
      }
      if (path === "/bot/account/me") {
        return (serverMe as NetworkMe | null)?.account
          ? json(200, { id: 7, nick: "Alice", admin: false, blocked: false })
          : json(401, { detail: "Not logged in." });
      }
      if (path === "/bot/saves") return json(200, { enabled: true, saves: [] });
      if (path === "/bot/lobbies") return json(200, { scanned: false, lobbies: [] });
      return json(200, {});
    }),
  );
  return calls;
}

const faction = (id: string, name: string): FactionInfo =>
  ({
    id,
    name,
    source: "base",
    home_system: null,
    home_planets: [],
    starting_fleet: null,
    preferred_colours: [],
    starting_tech_options: [],
    starting_tech_amount: 0,
    starting_tech: [],
    abilities: [],
    faction_tech: [],
    leaders: [],
    units: [],
    promissory_notes: [],
    commodities: 0,
    complexity: null,
    breakthrough: null,
    starting_units: [],
  }) as FactionInfo;

/** `/lobby` with the reason `StartScreen` sends along. */
function LobbyHome() {
  const { state } = useLocation() as { state: { notice?: string } | null };
  return (
    <>
      <h1>Lobby home</h1>
      <p>{state?.notice ?? "no notice"}</p>
    </>
  );
}

function renderStart(
  me: NetworkMe,
  opts: { lobbyCache?: unknown; strict?: boolean } = {},
) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  });
  serverMe = me;
  client.setQueryData(NETWORK_ME_KEY, me);
  client.setQueryData(SAVES_KEY, { enabled: true, saves: [] });
  client.setQueryData(["factions"], [faction("sol", "Federation of Sol")]);
  if (opts.lobbyCache !== undefined) client.setQueryData(LOBBY_KEY, opts.lobbyCache);
  const tree = (
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/?table=t1"]}>
        <Routes>
          <Route path="/" element={<StartScreen />} />
          <Route path="/lobby" element={<LobbyHome />} />
          <Route path="/login" element={<h1>Login home</h1>} />
          <Route path="/game" element={<h1>Game table home</h1>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  );
  render(opts.strict ? <StrictMode>{tree}</StrictMode> : tree);
  return client;
}

/** The tab remembers table t1, but the address bar does not name it (any way back to `/`). */
function onlyRememberTable() {
  window.history.replaceState(window.history.state, "", "/");
}

const publicMember: NetworkMe = {
  network: true,
  authenticated: true,
  player_id: null,
  host: false,
  public: true,
  account: true,
};

// Default: the tab is at table t1 and the address bar says so (`/?table=t1`).
beforeEach(() => {
  window.history.replaceState(window.history.state, "", "/");
  sessionStorage.clear();
  clearAllTableSeatTokens();
  setCurrentTableId("t1");
  preload.calls.length = 0;
  preload.cancel.mockClear();
});

afterEach(() => {
  vi.unstubAllGlobals();
  setCurrentTableId(null);
  sessionStorage.clear();
});

describe("StartScreen game preload (T-0924)", () => {
  it("starts once for the setup room and is cancelled when the screen unmounts", async () => {
    stubFetch(waitingLobby);
    renderStart(publicMember);
    expect(await screen.findByText("Exit setup stub")).toBeTruthy();
    expect(preload.calls).toHaveLength(1);
    const { root } = preload.calls[0];
    expect(root).toBeInstanceOf(HTMLElement);
    expect(root).toContainElement(screen.getByText("Exit setup stub"));
    cleanup();
    expect(preload.cancel).toHaveBeenCalled();
  });

  it("StrictMode's two effects cancel the first run and keep the second", async () => {
    stubFetch(waitingLobby);
    renderStart(publicMember, { strict: true });
    expect(await screen.findByText("Exit setup stub")).toBeTruthy();
    expect(preload.calls).toHaveLength(2);
    expect(preload.cancel).toHaveBeenCalledTimes(1);
  });

  it("stays quiet on the main menu", async () => {
    setCurrentTableId(null);
    stubFetch(waitingLobby);
    renderStart({
      network: false,
      authenticated: true,
      player_id: null,
      host: true,
      public: false,
    });
    expect(await screen.findByRole("button", { name: "Play" })).toBeTruthy();
    await act(() => Promise.resolve());
    expect(preload.calls).toHaveLength(0);
  });

  it("Start game pressed before the preload opens the game without waiting for it", async () => {
    stubFetch(waitingLobby);
    renderStart(publicMember);
    expect(await screen.findByText("Exit setup stub")).toBeTruthy();
    // The mocked preload never resolves; the room's Start game still navigates.
    expect(preload.calls).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Start game stub" }));
    expect(await screen.findByRole("heading", { name: "Game table home" })).toBeVisible();
    expect(preload.cancel).toHaveBeenCalled();
  });
});

describe("StartScreen layout CSS (T-0924)", () => {
  const css = readFileSync(resolve(__dirname, "StartScreen.module.css"), "utf8");
  const lobbyCss = readFileSync(
    resolve(__dirname, "../domains/setup/room/LobbyRoom.module.css"),
    "utf8",
  );
  const rule = (source: string, selector: string) =>
    source.match(new RegExp(`\\${selector}\\s*{([^}]*)}`))?.[1] ?? "";

  it("clips the zoomed start screen without making it a scroll container; the creator and the room keep their own scrollers", () => {
    // The start screen itself must not scroll (focus jump on the scaled screen).
    expect(rule(css, ".root")).toContain("overflow: clip");
    expect(rule(css, ".root")).not.toContain("overflow: hidden");
    // `.setupScreen` scrolls the creator / lobby browser; the room is a stage that
    // overrides it with hidden and scrolls inside its own seat list.
    expect(rule(css, ".setupScreen")).toContain("overflow-y: auto");
    expect(rule(css, ".setupScreenStage")).toContain("overflow: hidden");
    expect(rule(lobbyCss, ".stage")).toContain("overflow: clip");
    expect(rule(lobbyCss, ".seatList")).toContain("overflow-y: auto");
  });
});

describe("StartScreen leaveLobby", () => {
  it("public mode: leaves the current table once and lands in /lobby, never closing it", async () => {
    const calls = stubFetch();
    renderStart({
      network: true,
      authenticated: true,
      player_id: null,
      host: false,
      public: true,
      account: true,
    });
    // The setup view sits inert behind the menu until entered, so the stub
    // is found by text and fired directly.
    const exit = await screen.findByText("Exit setup stub");
    fireEvent.click(exit);
    fireEvent.click(exit);

    expect(await screen.findByRole("heading", { name: "Lobby home" })).toBeVisible();
    expect(
      calls.filter((c) => c.path === "/bot/tables/t1/leave" && c.init?.method === "POST"),
    ).toHaveLength(1);
    expect(calls.some((c) => c.path === "/bot/lobby/close")).toBe(false);
    // Their own Leave: nobody closed the lobby or removed them.
    expect(screen.getByText("no notice")).toBeVisible();
  });

  it("arrival at a joined table (refresh at ?table=): opens the setup view directly", async () => {
    storeSeatToken("seat-token-t1", "t1");
    stubFetch();
    renderStart({
      network: true,
      authenticated: true,
      player_id: null,
      host: false,
      public: true,
      account: true,
    });
    // The setup view is the active one (not inert behind the menu), so the
    // wizard stub is reachable by role without any menu click.
    expect(
      await screen.findByRole("button", { name: "Exit setup stub" }),
    ).toBeVisible();
  });

  it("arrival at a started table (member): goes straight to /game, no lobby room", async () => {
    storeSeatToken("seat-token-t1", "t1");
    stubFetch({ ...waitingLobby, game_started: true });
    renderStart({
      network: true,
      authenticated: true,
      player_id: "p1",
      host: false,
      public: true,
      account: true,
    });
    expect(await screen.findByRole("heading", { name: "Game table home" })).toBeVisible();
  });

  it("arrival at a started table (host): goes to /game, never the lobby room", async () => {
    storeSeatToken("seat-token-t1", "t1");
    stubFetch({ ...waitingLobby, you: "host", game_started: true });
    renderStart({
      network: true,
      authenticated: true,
      player_id: "p1",
      host: true,
      public: true,
      account: true,
    });
    expect(await screen.findByRole("heading", { name: "Game table home" })).toBeVisible();
  });

  it("arrival at a started table (spectator): goes to /game, not the spectator note", async () => {
    storeSeatToken("watch-token-t1", "t1");
    stubFetch({ ...waitingLobby, you: "mw", game_started: true });
    renderStart({
      network: true,
      authenticated: true,
      player_id: null,
      host: false,
      spectator: true,
      public: true,
      account: true,
    });
    expect(await screen.findByRole("heading", { name: "Game table home" })).toBeVisible();
  });

  it("arrival with a stale/kicked token (you absent, game started): membership wins -> /lobby", async () => {
    storeSeatToken("stale-token", "t1");
    stubFetch({ ...waitingLobby, you: null, game_started: true });
    renderStart({
      network: true,
      authenticated: false,
      player_id: null,
      host: false,
      public: true,
      account: true,
    });
    expect(await screen.findByRole("heading", { name: "Lobby home" })).toBeVisible();
  });

  it("cached waiting lobby does not decide arrival: only the fresh started answer sends to /game", async () => {
    storeSeatToken("seat-token-t1", "t1");
    stubFetch({ ...waitingLobby, game_started: true });
    const client = renderStart(
      {
        network: true,
        authenticated: true,
        player_id: "p1",
        host: false,
        public: true,
        account: true,
      },
      { lobbyCache: waitingLobby },
    );
    // The cached waiting answer alone must not settle the arrival…
    expect(screen.getByText("Exit setup stub")).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Game table home" })).toBeNull();
    // …the refetch after mount answers "started" and routes to the game.
    await act(async () => {
      await client.invalidateQueries({ queryKey: LOBBY_KEY });
    });
    expect(await screen.findByRole("heading", { name: "Game table home" })).toBeVisible();
  });

  it("StrictMode double mount: started arrival still lands in /game exactly once", async () => {
    storeSeatToken("seat-token-t1", "t1");
    stubFetch({ ...waitingLobby, game_started: true });
    renderStart(
      {
        network: true,
        authenticated: true,
        player_id: "p1",
        host: false,
        public: true,
        account: true,
      },
      { strict: true },
    );
    expect(await screen.findByRole("heading", { name: "Game table home" })).toBeVisible();
  });

  it("spectator presses Return to lobby while /lobby is still pending: /game (public)", async () => {
    onlyRememberTable();
    stubFetch(waitingLobby, { lobbyPending: true });
    renderStart({
      network: true,
      authenticated: true,
      player_id: null,
      host: false,
      spectator: true,
      public: true,
      account: true,
    });
    fireEvent.click(await screen.findByRole("button", { name: "Return to lobby" }));
    expect(await screen.findByRole("heading", { name: "Game table home" })).toBeVisible();
  });

  it("LAN spectator presses Return to lobby: old path into the setup view", async () => {
    setCurrentTableId(null);
    stubFetch({ ...waitingLobby, you: "mw", game_started: true });
    renderStart({
      network: true,
      authenticated: true,
      player_id: null,
      host: false,
      spectator: true,
    });
    fireEvent.click(await screen.findByRole("button", { name: "Return to lobby" }));
    expect(
      await screen.findByRole("button", { name: "Exit setup stub" }),
    ).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Game table home" })).toBeNull();
  });

  it("arrival at a table that turns out not to exist: no lobby room, whatever the default table answers", async () => {
    storeSeatToken("seat-token-t1", "t1");
    stubFetch({ ...waitingLobby, you: "host" }, { lobbyPending: true });
    renderStart({ ...publicMember, host: true });
    expect(await screen.findByRole("button", { name: "Exit setup stub" })).toBeVisible();
    // The fetch wrapper's recovery drops the dead table mid-arrival. (An account holder is
    // then taken to /lobby by `PublicModeGuard`.)
    act(() => setCurrentTableId(null));
    expect(await screen.findByRole("button", { name: "Play" })).toBeVisible();
    expect(screen.queryByRole("button", { name: "Exit setup stub" })).toBeNull();
  });

  it("table deleted while its lobby is open: /lobby with the reason, never another table's lobby", async () => {
    storeSeatToken("seat-token-t1", "t1");
    let deleted = false;
    stubFetch(() => {
      if (!deleted) return json(200, waitingLobby);
      // Without the dead table id the backend answers for the default table.
      return getCurrentTableId() === "t1"
        ? json(404, { detail: "Unknown table." })
        : json(200, { ...waitingLobby, name: "Default table", you: "host" });
    });
    const client = renderStart(publicMember);
    await waitFor(() =>
      expect(screen.getByText("Exit setup stub")).toHaveAttribute("data-live", "true"),
    );
    deleted = true;
    await act(async () => {
      await client.invalidateQueries({ queryKey: LOBBY_KEY });
    });
    expect(await screen.findByRole("heading", { name: "Lobby home" })).toBeVisible();
    expect(screen.getByText(/You are no longer in that lobby/)).toBeVisible();
    expect(getCurrentTableId()).toBeNull();
  });

  it.each([
    ["public table: /lobby with the reason", "t1", true, "Lobby home"],
    ["LAN lobby: the LAN lobby list with the reason", null, false, null],
  ])("player removed in setup, %s", async (_name, table, isPublic, heading) => {
    setCurrentTableId(table);
    let removed = false;
    stubFetch(() => json(200, { ...waitingLobby, you: removed ? null : "m1" }));
    const me = { ...publicMember, public: isPublic, account: isPublic };
    const client = renderStart(me);
    if (!isPublic) fireEvent.click(await screen.findByRole("button", { name: "Return to lobby" }));
    await waitFor(() =>
      expect(screen.getByText("Exit setup stub")).toHaveAttribute("data-live", "true"),
    );
    removed = true;
    serverMe = { ...me, authenticated: false };
    await act(async () => {
      await client.invalidateQueries({ queryKey: LOBBY_KEY });
    });
    expect(await screen.findByText(/You are no longer in that lobby/)).toBeVisible();
    if (heading) expect(screen.getByRole("heading", { name: heading })).toBeVisible();
    else expect(screen.queryByRole("heading", { name: "Lobby home" })).toBeNull();
  });

  /** Real wire answer (`get_me`) for a member's seat token without a login session. */
  const expiredHost: NetworkMe = {
    network: true,
    authenticated: true,
    player_id: null,
    host: false,
    member_id: "m1",
    name: "Alice",
    spectator: false,
    account: false,
    admin: false,
    public: true,
  };

  it.each([false, true])(
    "reload at the own table after the login expired: /login (StrictMode %s)",
    async (strict) => {
      storeSeatToken("seat-token-t1", "t1");
      stubFetch(waitingLobby);
      renderStart(expiredHost, { strict });
      expect(await screen.findByRole("heading", { name: "Login home" })).toBeVisible();
      // Still remembered, so /lobby offers the way back after signing in.
      expect(getCurrentTableId()).toBe("t1");
      expect(getSeatToken("t1")).toBe("seat-token-t1");
    },
  );

  it.each<[string, NetworkMe, string | null, Record<string, unknown>]>([
    ["signed-in member", { ...expiredHost, account: true }, "t1", {}],
    ["spectator", { ...expiredHost, spectator: true }, "t1", {}],
    ["host-token operator", { ...expiredHost, host: true }, "t1", { you: "host" }],
    ["LAN guest", { ...expiredHost, public: false }, null, {}],
  ])("%s is not sent to /login", async (_who, me, table, lobby) => {
    setCurrentTableId(table);
    const calls = stubFetch({ ...waitingLobby, ...lobby });
    renderStart(me);
    if (table === null) {
      fireEvent.click(await screen.findByRole("button", { name: "Return to lobby" }));
    }
    await waitFor(() =>
      expect(screen.getByText("Exit setup stub")).toHaveAttribute("data-live", "true"),
    );
    expect(calls.some((c) => c.path === "/bot/lobby")).toBe(true);
    await act(async () => {});
    expect(screen.queryByRole("heading", { name: "Login home" })).toBeNull();
    expect(screen.getByText("Exit setup stub")).toBeInTheDocument();
  });

  it("started game with an expired login: the seat token still opens the game, no /login", async () => {
    storeSeatToken("seat-token-t1", "t1");
    stubFetch({ ...waitingLobby, game_started: true });
    renderStart({ ...expiredHost, player_id: "p1" });
    expect(await screen.findByRole("heading", { name: "Game table home" })).toBeVisible();
  });

  it("/network/me failing, even after an older 'logged out' answer: no /login", async () => {
    let answerLobby: (res: Response) => void = () => undefined;
    stubFetch(() => new Promise<Response>((resolve) => (answerLobby = resolve)));
    const client = renderStart(expiredHost);
    serverMe = null;
    await act(async () => {
      await client.invalidateQueries({ queryKey: NETWORK_ME_KEY });
    });
    expect(client.getQueryState(NETWORK_ME_KEY)?.status).toBe("error");
    await act(async () => {
      answerLobby(await json(200, waitingLobby));
    });
    await waitFor(() =>
      expect(screen.getByText("Exit setup stub")).toHaveAttribute("data-live", "true"),
    );
    expect(screen.queryByRole("heading", { name: "Login home" })).toBeNull();
  });

  it("reload of the menu with a table only remembered by the tab: the menu stays", async () => {
    storeSeatToken("seat-token-t1", "t1");
    onlyRememberTable();
    const calls = stubFetch({ ...waitingLobby, game_started: true });
    renderStart({ ...publicMember, player_id: "p1" });
    await waitFor(() => expect(calls.some((c) => c.path === "/bot/lobby")).toBe(true));
    await act(async () => {});
    expect(screen.getByRole("button", { name: "Exit setup stub", hidden: true })).toHaveAttribute(
      "data-live",
      "false",
    );
    expect(screen.queryByRole("button", { name: "Exit setup stub" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Game table home" })).toBeNull();
  });

  it("arrival at a waiting table stays in the setup view (no redirect)", async () => {
    storeSeatToken("seat-token-t1", "t1");
    stubFetch();
    renderStart({
      network: true,
      authenticated: true,
      player_id: null,
      host: false,
      public: true,
      account: true,
    });
    expect(
      await screen.findByRole("button", { name: "Exit setup stub" }),
    ).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Game table home" })).toBeNull();
  });

  it("host-token operator without an account: Leave lobby goes to the main menu, never /login or a table leave", async () => {
    storeSeatToken("seat-token-t1", "t1");
    const calls = stubFetch({ ...waitingLobby, you: "host" });
    renderStart({
      network: true,
      authenticated: true,
      player_id: null,
      host: true,
      public: true,
      account: false,
    });
    fireEvent.click(await screen.findByText("Exit setup stub"));
    expect(await screen.findByRole("button", { name: "Play" })).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Lobby home" })).toBeNull();
    expect(calls.some((c) => c.path.includes("/tables/"))).toBe(false);
  });

  it("local mode: the host still closes the lobby and no table leave is sent", async () => {
    setCurrentTableId(null);
    const calls = stubFetch();
    renderStart({
      network: false,
      authenticated: true,
      player_id: null,
      host: true,
      public: false,
    });
    fireEvent.click(await screen.findByText("Exit setup stub"));

    await waitFor(() =>
      expect(
        calls.filter((c) => c.path === "/bot/lobby/close"),
      ).toHaveLength(1),
    );
    expect(calls.some((c) => c.path.includes("/leave"))).toBe(false);
    expect(screen.queryByRole("heading", { name: "Lobby home" })).toBeNull();
  });
});

/** The in-game page: every way out to the menu, on its real component where it has one. */
function GamePageStub() {
  const navigate = useNavigate();
  const { removeTab } = usePersistentGameTabs();
  return (
    <>
      <h1>Game table home</h1>
      <Logo />
      <button type="button" onClick={() => removeTab("m1")}>
        Close tab
      </button>
      {/* `VictoryScreen` summary: a plain `navigate("/")`. */}
      <button type="button" onClick={() => navigate("/")}>
        Victory: main menu
      </button>
    </>
  );
}

describe("leaving the game after a refresh at the table", () => {
  const originalFetch = window.fetch;
  afterEach(() => {
    window.fetch = originalFetch;
    localStorage.removeItem("activeTabs");
    window.history.replaceState(null, "", "/");
  });

  it.each([
    ["Logo", "/game?table=t1", () => screen.getByRole("link", { name: "Custodian Engine" })],
    ["victory screen", "/game?table=t1", () => screen.getByRole("button", { name: "Victory: main menu" })],
    ["last game tab", "/game/m1?table=t1", () => screen.getByRole("button", { name: "Close tab" })],
  ])("%s: the player stays out of the running game", async (_exit, url, control) => {
    storeSeatToken("seat-token-t1", "t1");
    window.history.replaceState(null, "", url);
    const calls = stubFetch({ ...waitingLobby, game_started: true });
    installActorIdentity(); // the page load itself, at the game's own address
    const me: NetworkMe = { ...publicMember, player_id: "p1" };
    serverMe = me;
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false, staleTime: Infinity } },
    });
    client.setQueryData(NETWORK_ME_KEY, me);
    client.setQueryData(SAVES_KEY, { enabled: true, saves: [] });
    client.setQueryData(["factions"], [faction("sol", "Federation of Sol")]);
    render(
      <StrictMode>
        <QueryClientProvider client={client}>
          <BrowserRouter>
            <Routes>
              <Route path="/" element={<StartScreen />} />
              <Route path="/game" element={<GamePageStub />} />
              <Route path="/game/:mapid" element={<GamePageStub />} />
              <Route path="/lobby" element={<h1>Lobby home</h1>} />
            </Routes>
          </BrowserRouter>
        </QueryClientProvider>
      </StrictMode>,
    );
    expect(await screen.findByRole("heading", { name: "Game table home" })).toBeVisible();
    fireEvent.click(control());

    await screen.findByText("Exit setup stub"); // the start screen is up
    await waitFor(() => expect(calls.some((c) => c.path === "/bot/lobby")).toBe(true));
    await act(async () => {
      await client.invalidateQueries({ queryKey: LOBBY_KEY });
    });
    expect(window.location.pathname).toBe("/");
    expect(screen.queryByRole("heading", { name: "Game table home" })).toBeNull();
    // Not in the lobby room either: that view is inert behind the menu / lobby list.
    expect(screen.queryByRole("button", { name: "Exit setup stub" })).toBeNull();
  });
});

describe("expired login, the whole way round on the real pages", () => {
  let signedIn = false;
  let visited: string[] = [];

  function renderPages(startSignedIn: boolean) {
    storeSeatToken("seat-token-t1", "t1"); // the address already is `/?table=t1`
    signedIn = startSignedIn;
    visited = [];
    const account = { id: 7, nick: "Alice", admin: false, blocked: false };
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string) => {
        if (path === "/bot/network/me") {
          return json(200, { ...publicMember, account: signedIn, host: signedIn });
        }
        if (path === "/bot/lobby") return json(200, { ...waitingLobby, you: signedIn ? "host" : "m1" });
        if (path === "/bot/account/me") {
          return signedIn ? json(200, account) : json(401, { detail: "Not logged in." });
        }
        if (path === "/bot/account/login") {
          signedIn = true;
          return json(200, account);
        }
        if (path === "/bot/tables") {
          return json(200, [
            {
              table_id: "t1",
              name: "Alpha",
              visibility: "public",
              state: "waiting",
              closing: false,
              creator_account_id: 7,
              host_account_id: 7,
              created_at: 1,
              save_name: null,
              invited_account_ids: [],
              members: [],
            },
          ]);
        }
        if (path === "/bot/tables/t1/join") {
          return json(200, {
            table_id: "t1",
            account_id: 7,
            member_id: "m1",
            name: "Alice",
            token: "seat-token-t1",
            player_id: null,
            spectator: false,
            host: true,
          });
        }
        if (path === "/bot/saves") return json(200, { enabled: true, saves: [] });
        if (path === "/bot/lobby-hub/online") return json(200, { accounts: [] });
        if (path.startsWith("/bot/lobby-hub/chat")) return json(200, { messages: [] });
        return json(200, []);
      }),
    );
    function Track() {
      const { pathname } = useLocation();
      if (visited.at(-1) !== pathname) visited.push(pathname);
      return null;
    }
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(["factions"], [faction("sol", "Federation of Sol")]);
    render(
      <QueryClientProvider client={client}>
        <BrowserRouter>
          <Track />
          <Routes>
            <Route
              path="/"
              element={
                <PublicModeGuard>
                  <StartScreen />
                </PublicModeGuard>
              }
            />
            <Route path="/lobby" element={<LobbyPage />} />
            <Route path="/login" element={<LoginPage />} />
          </Routes>
        </BrowserRouter>
      </QueryClientProvider>,
    );
    return client;
  }

  it("the login expires while the table's lobby is open: /login, and it stays there", async () => {
    const client = renderPages(true);
    await waitFor(() =>
      expect(screen.getByText("Exit setup stub")).toHaveAttribute("data-live", "true"),
    );
    signedIn = false;
    await act(async () => {
      await client.invalidateQueries({ queryKey: LOBBY_KEY });
    });
    expect(await screen.findByLabelText("Nick")).toBeVisible();
    await act(async () => {});
    expect(visited.at(-1)).toBe("/login");
    expect(visited.filter((path) => path === "/login")).toHaveLength(1);
  });

  it("table -> /login -> /lobby -> the same table, without a redirect loop", async () => {
    renderPages(false);
    fireEvent.change(await screen.findByLabelText("Nick"), { target: { value: "Alice" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "secret-1" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    fireEvent.click(await screen.findByRole("button", { name: "Return to current table" }));
    await waitFor(() =>
      expect(screen.getByText("Exit setup stub")).toHaveAttribute("data-live", "true"),
    );
    expect(window.location.search).toBe("?table=t1");
    expect(visited).toEqual(["/", "/login", "/lobby", "/"]);
  });
});
