/*
 * The Play screen (RULES.md 44.5b): create a lobby, the live list, joining.
 * The backend is a stubbed `fetch`; navigation to another computer is checked through
 * `lobbyNavigation.test.ts` (jsdom cannot change the origin).
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import LobbyBrowser, { type LobbyBrowserProps } from "./LobbyBrowser";
import { usePlayerName } from "./playerName";
import type { LobbyListing, SaveEntry } from "./useLobby";
import type { NetworkMe } from "./useNetworkMe";
import { useAppStore } from "@/state/appStore";

const HOST: NetworkMe = { network: false, authenticated: true, player_id: null, host: true };
const VISITOR: NetworkMe = { network: true, authenticated: false, player_id: null, host: false };

const lobby = (over: Partial<LobbyListing>): LobbyListing => ({
  id: "a",
  name: "Friday game",
  host_name: "Ania",
  players: 1,
  capacity: 4,
  bots: 0,
  status: "open",
  url: "http://10.147.17.5:8000",
  own: false,
  vps_to_win: null,
  map_kind: "default",
  tags: [],
  round: null,
  phase: null,
  last_move_at: null,
  seats: [],
  spectators: 0,
  ...over,
});

const save = (over: Partial<SaveEntry>): SaveEntry => ({
  name: "friday",
  modified: 0,
  round_number: 2,
  phase: "action",
  players: ["Ania", "Olek"],
  broken: false,
  current: false,
  ...over,
});

function setup(
  me: NetworkMe,
  lobbies: LobbyListing[],
  props: Partial<LobbyBrowserProps> = {},
  saves: SaveEntry[] = [],
) {
  const calls: { path: string; body: unknown }[] = [];
  const gets: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string, init?: { method?: string; body?: string }) => {
      if (init?.method === "POST") calls.push({ path, body: JSON.parse(init.body ?? "null") });
      else gets.push(path);
      const body = path.endsWith("/network/me")
        ? me
        : path.endsWith("/lobbies")
          ? { scanned: me.host, lobbies }
          : path.endsWith("/saves/load")
            ? {}
            : path.endsWith("/saves")
              ? { enabled: true, saves }
              : path.endsWith("/lobby/join")
                ? { member_id: "m1", name: "Olek", token: "t" }
                : path.endsWith("/lobby/watch")
                  ? { member_id: "w1", name: "Olek", token: "wt", spectator: true }
                  : {};
      return Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
    }),
  );
  const handlers = {
    onBack: vi.fn(),
    onSettings: vi.fn(),
    onCreate: vi.fn(() => Promise.resolve()),
    onEnterLobby: vi.fn(),
    onEnterGame: vi.fn(),
  };
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <LobbyBrowser active notice={null} {...handlers} {...props} />
    </QueryClientProvider>,
  );
  return { calls, gets, ...handlers };
}

describe("LobbyBrowser", () => {
  beforeEach(() => usePlayerName.setState({ name: "Olek" }));
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
    localStorage.clear();
    useAppStore.setState({ isSpectator: false });
  });

  it("creates a listed lobby named after the player by default", async () => {
    const { onCreate } = setup(HOST, []);
    fireEvent.click(await screen.findByRole("button", { name: "Create lobby" }));
    await waitFor(() =>
      expect(onCreate).toHaveBeenCalledWith({
        hostName: "Olek",
        lobbyName: "Olek's lobby",
        listed: true,
        solo: false,
      }),
    );
  });

  it("never lists a solo game", async () => {
    const { onCreate } = setup(HOST, []);
    fireEvent.click(await screen.findByRole("button", { name: "Solo vs bots" }));
    await waitFor(() =>
      expect(onCreate).toHaveBeenCalledWith(expect.objectContaining({ solo: true, listed: false })),
    );
  });

  it("asks for a name before anything else", async () => {
    usePlayerName.setState({ name: "  " });
    const { onCreate } = setup(HOST, []);
    fireEvent.click(await screen.findByRole("button", { name: "Create lobby" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Enter your name first.");
    expect(screen.getByRole("textbox", { name: "Your name" })).toHaveFocus();
    expect(onCreate).not.toHaveBeenCalled();
  });

  it("lets a player join only lobbies that still have room", async () => {
    setup(HOST, [
      lobby({}),
      lobby({ id: "b", name: "Packed", status: "full", players: 4 }),
      lobby({ id: "c", name: "Running", status: "in_game", bots: 2 }),
    ]);
    expect(await screen.findByRole("button", { name: "Join Friday game" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Join Packed" })).toBeDisabled();
    // Running games live on the Watch tab, with a Watch button instead of Join.
    expect(screen.queryByRole("button", { name: "Watch Running" })).toBeNull();
    fireEvent.click(screen.getByRole("tab", { name: /Watch/ }));
    expect(await screen.findByRole("button", { name: "Watch Running" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Join Running" })).toBeNull();
    const running = screen.getByRole("listitem", { name: "Running" });
    expect(within(running).getByText("Hosted by Ania")).toBeVisible();
    // Filled counts humans + bots (1 + 2), matching the filled dots.
    expect(within(running).getByText("3/6 filled · 3 free · 2 bots")).toBeVisible();
  });

  it("shows seats, round, map, tags, VP and age on a rich row, with the action named by the lobby", async () => {
    setup(HOST, [
      lobby({
        name: "Rich game",
        players: 2,
        capacity: 4,
        bots: 1,
        vps_to_win: 10,
        map_kind: "random",
        tags: ["pok", "pax"],
        seats: [
          { kind: "human" },
          { kind: "bot" },
          { kind: "open" },
          { kind: "human" },
          { kind: "open" },
        ],
        spectators: 2,
        last_move_at: new Date(Date.now() - 5 * 60_000).toISOString(),
      }),
    ]);
    const row = await screen.findByRole("listitem", { name: "Rich game" });
    expect(within(row).getByRole("button", { name: "Join Rich game" })).toBeEnabled();
    expect(within(row).getByText("Hosted by Ania · 2 watching · moved 5 min ago")).toBeVisible();
    // 2 humans + 1 bot are filled, matching the dots.
    expect(within(row).getByText("3/5 filled · 2 free · 1 bot")).toBeVisible();
    expect(within(row).getByText("Random map")).toBeVisible();
    expect(within(row).getByText("10 VP")).toBeVisible();
    expect(within(row).getByText("PoK")).toBeVisible();
    expect(within(row).getByText("PAX")).toBeVisible();
  });

  it("offers the host's own open lobby back and blocks joining others meanwhile", async () => {
    const { onEnterLobby, calls } = setup({ ...HOST, network: true }, [
      lobby({ id: "me", name: "Mine", own: true, url: null }),
      lobby({}),
    ]);
    fireEvent.click(await screen.findByRole("button", { name: "Return to lobby" }));
    expect(onEnterLobby).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Join Friday game" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Create lobby" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(calls.map((c) => c.path)).toContain("/bot/lobby/close"));
  });

  it("asks before a new lobby disconnects friends from the running game", async () => {
    const running = lobby({ id: "me", name: "Mine", own: true, url: null, status: "in_game" });
    const { onCreate } = setup({ ...HOST, network: true }, [{ ...running, players: 3 }]);
    fireEvent.click(await screen.findByRole("tab", { name: /Watch/ }));
    await screen.findByRole("button", { name: "Return to game" });
    fireEvent.click(screen.getByRole("button", { name: "Create lobby" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Your friends are still in");
    expect(onCreate).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Keep the game" }));
    expect(screen.queryByRole("alert")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Create lobby" }));
    fireEvent.click(screen.getByRole("button", { name: "Disconnect and start new" }));
    await waitFor(() => expect(onCreate).toHaveBeenCalledTimes(1));
  });

  it("does not ask when only the host played", async () => {
    const solo = lobby({ id: "me", name: "Mine", own: true, url: null, status: "in_game" });
    const { onCreate } = setup({ ...HOST, network: true }, [solo]);
    fireEvent.click(await screen.findByRole("tab", { name: /Watch/ }));
    await screen.findByRole("button", { name: "Return to game" });
    fireEvent.click(screen.getByRole("button", { name: "Solo vs bots" }));
    await waitFor(() => expect(onCreate).toHaveBeenCalledTimes(1));
  });

  it("joins the lobby of the server a visitor is on, without hosting options", async () => {
    const { onEnterLobby, calls } = setup(VISITOR, [lobby({ own: true, url: null })]);
    fireEvent.click(await screen.findByRole("button", { name: "Join Friday game" }));
    await waitFor(() => expect(onEnterLobby).toHaveBeenCalled());
    expect(calls).toContainEqual({ path: "/bot/lobby/join", body: { name: "Olek" } });
    expect(screen.queryByRole("button", { name: "Create lobby" })).toBeNull();
    expect(screen.queryByRole("form", { name: "Join by address" })).toBeNull();
  });

  it("shows three tabs with live counts", async () => {
    setup(
      HOST,
      [lobby({}), lobby({ id: "c", name: "Running", status: "in_game", url: null })],
      {},
      [save({})],
    );
    expect(await screen.findByRole("tab", { name: /Open lobbies 1/ })).toBeVisible();
    expect(screen.getByRole("tab", { name: /Your games 1/ })).toBeVisible();
    expect(screen.getByRole("tab", { name: /^Watch 1$/ })).toBeVisible();
    expect(screen.getByRole("tab", { name: /Open lobbies 1/ })).toHaveAttribute("aria-selected", "true");
  });

  it("search narrows the rows by lobby or host name", async () => {
    setup(HOST, [
      lobby({}),
      lobby({ id: "b", name: "Sunday game", host_name: "Bob" }),
    ]);
    await screen.findByRole("button", { name: "Join Friday game" });
    fireEvent.change(screen.getByRole("searchbox", { name: "Search lobbies" }), {
      target: { value: "bob" },
    });
    expect(screen.queryByRole("button", { name: "Join Friday game" })).toBeNull();
    expect(screen.getByRole("button", { name: "Join Sunday game" })).toBeVisible();
  });

  it("filters popover narrows by free seats together with the search", async () => {
    setup(HOST, [
      lobby({}),
      lobby({ id: "b", name: "Packed", status: "full", players: 4 }),
    ]);
    await screen.findByRole("button", { name: "Join Friday game" });
    fireEvent.click(screen.getByRole("button", { name: "Filters" }));
    fireEvent.click(screen.getByRole("checkbox", { name: "Free seats only" }));
    expect(screen.queryByRole("button", { name: "Join Packed" })).toBeNull();
    expect(screen.getByRole("button", { name: "Join Friday game" })).toBeVisible();
    fireEvent.change(screen.getByRole("searchbox", { name: "Search lobbies" }), {
      target: { value: "zzz" },
    });
    expect(screen.queryByRole("button", { name: "Join Friday game" })).toBeNull();
    expect(screen.getByText("No lobbies match")).toBeVisible();
  });

  it("Refresh refetches the lobby list", async () => {
    const { gets } = setup(HOST, [lobby({})]);
    await screen.findByRole("button", { name: "Join Friday game" });
    const before = gets.filter((g) => g.endsWith("/lobbies")).length;
    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    await waitFor(() =>
      expect(gets.filter((g) => g.endsWith("/lobbies")).length).toBeGreaterThan(before),
    );
  });

  // A network guest on the host's server (not the local/host identity) watches same-origin.
  it("Watch opens a running game on this server read-only via /lobby/watch", async () => {
    const { onEnterGame, calls } = setup(VISITOR, [
      lobby({ id: "c", name: "Running", status: "in_game", url: null }),
    ]);
    fireEvent.click(await screen.findByRole("tab", { name: /^Watch 1$/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Watch Running" }));
    await waitFor(() => expect(onEnterGame).toHaveBeenCalled());
    expect(calls).toContainEqual({ path: "/bot/lobby/watch", body: { name: "Olek" } });
    expect(useAppStore.getState().isSpectator).toBe(true);
  });

  it("Watch on a friend's server navigates there with a watch intent (no cross-origin POST)", async () => {
    const originalLocation = window.location;
    const assign = vi.fn();
    Object.defineProperty(window, "location", {
      configurable: true,
      value: {
        assign,
        origin: originalLocation.origin,
        protocol: originalLocation.protocol,
        port: originalLocation.port,
        search: "",
        href: originalLocation.href,
        pathname: "/",
      },
    });
    try {
      const { onEnterGame, calls } = setup(HOST, [
        lobby({ id: "c", name: "Running", status: "in_game", url: "http://10.147.17.5:8000" }),
      ]);
      fireEvent.click(await screen.findByRole("tab", { name: /^Watch 1$/ }));
      fireEvent.click(await screen.findByRole("button", { name: "Watch Running" }));
      await waitFor(() => expect(assign).toHaveBeenCalledTimes(1));
      const target = new URL(assign.mock.calls[0][0] as string);
      expect(target.origin).toBe("http://10.147.17.5:8000");
      expect(target.searchParams.get("watch")).toBe("1");
      expect(target.searchParams.get("name")).toBe("Olek");
      expect(target.searchParams.get("home")).toBe(originalLocation.origin);
      expect(calls.some((c) => c.path.includes("/lobby/watch"))).toBe(false);
      expect(onEnterGame).not.toHaveBeenCalled();
    } finally {
      Object.defineProperty(window, "location", { configurable: true, value: originalLocation });
    }
  });

  it("on load, a ?watch=1 arrival mints the spectator token on this server and enters the game", async () => {
    window.history.pushState({}, "", "/?watch=1&name=Arrival&home=http://localhost:8000");
    try {
      usePlayerName.setState({ name: "StoredName" });
      const { onEnterGame, calls } = setup(VISITOR, []);
      await waitFor(() => expect(onEnterGame).toHaveBeenCalled());
      expect(calls).toContainEqual({ path: "/bot/lobby/watch", body: { name: "Arrival" } });
      expect(window.location.search).not.toContain("watch=1");
    } finally {
      window.history.pushState({}, "", "/");
    }
  });

  it("Your games loads a save and hands over to the game", async () => {
    const { onEnterGame, calls } = setup(HOST, [], {}, [save({})]);
    fireEvent.click(await screen.findByRole("tab", { name: /Your games 1/ }));
    fireEvent.click(await screen.findByRole("button", { name: "Load friday" }));
    await waitFor(() => expect(onEnterGame).toHaveBeenCalled());
    expect(calls).toContainEqual({ path: "/bot/saves/load", body: { name: "friday" } });
  });

  it("rejects something that is not an address", async () => {
    setup(HOST, []);
    fireEvent.change(await screen.findByRole("textbox", { name: "Join by address" }), {
      target: { value: "my friend" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Enter an address");
  });
});
