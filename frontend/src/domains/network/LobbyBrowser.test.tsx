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
import type { LobbyListing } from "./useLobby";
import type { NetworkMe } from "./useNetworkMe";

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
  ...over,
});

function setup(me: NetworkMe, lobbies: LobbyListing[], props: Partial<LobbyBrowserProps> = {}) {
  const calls: { path: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string, init?: { method?: string; body?: string }) => {
      if (init?.method === "POST") calls.push({ path, body: JSON.parse(init.body ?? "null") });
      const body = path.endsWith("/network/me")
        ? me
        : path.endsWith("/lobbies")
          ? { scanned: me.host, lobbies }
          : path.endsWith("/lobby/join")
            ? { member_id: "m1", name: "Olek", token: "t" }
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
  return { calls, ...handlers };
}

describe("LobbyBrowser", () => {
  beforeEach(() => usePlayerName.setState({ name: "Olek" }));
  afterEach(() => {
    vi.unstubAllGlobals();
    sessionStorage.clear();
    localStorage.clear();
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
    expect(screen.getByRole("button", { name: "Join Running" })).toBeDisabled();
    const running = screen.getByRole("listitem", { name: "Running" });
    expect(within(running).getByText("Hosted by Ania · 1 / 4 players · 2 bots")).toBeVisible();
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

  it("rejects something that is not an address", async () => {
    setup(HOST, []);
    fireEvent.change(await screen.findByRole("textbox", { name: "Join by address" }), {
      target: { value: "my friend" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Enter an address");
  });
});
