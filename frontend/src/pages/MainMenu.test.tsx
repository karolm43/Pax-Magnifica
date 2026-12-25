/* Main menu for everybody (RULES.md 44.5b): host, visitor, visitor already in a lobby or game. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import type { NetworkMe } from "@/domains/network/useNetworkMe";
import { NETWORK_ME_KEY } from "@/domains/network/useNetworkMe";
import { SAVES_KEY } from "@/domains/network/useLobby";
import { ACCOUNT_ME_KEY, type AccountView } from "@/domains/account/accountApi";
import { markWhatsNewSeen } from "@/content/whatsNew";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { useSettingsStore } from "@/state/appStore";
import MainMenu from "./MainMenu";

function setup(
  me: NetworkMe,
  opts: { account?: AccountView | null; probe?: boolean } = {},
) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  });
  client.setQueryData(NETWORK_ME_KEY, me);
  if ("account" in opts) client.setQueryData(ACCOUNT_ME_KEY, opts.account);
  client.setQueryData(SAVES_KEY, { enabled: true, saves: [] });
  // Factions already loaded (as StartScreen gates the menu on them), so the
  // transmission hero is ready and seeded from this list.
  const faction = (id: string, name: string): FactionInfo => ({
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
  });
  client.setQueryData(["factions"], [
    faction("hacan", "The Emirates of Hacan"),
    faction("letnev", "The Barony of Letnev"),
  ]);
  const handlers = {
    onPlay: vi.fn(),
    onTraining: vi.fn(),
    onReturnToLobby: vi.fn(),
    onLoad: vi.fn(),
    onSettings: vi.fn(),
    onGuide: vi.fn(),
    onRules: vi.fn(),
    onComponents: vi.fn(),
    onNews: vi.fn(),
    onContinue: vi.fn(),
    onLoadClose: vi.fn(),
  };
  const menu = <MainMenu isGuest={!me.host} loadOpen={false} {...handlers} />;
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        {opts.probe ? (
          <Routes>
            <Route path="/" element={menu} />
            <Route path="/login" element={<h1>Login home</h1>} />
            <Route path="/lobby" element={<h1>Lobby home</h1>} />
          </Routes>
        ) : (
          menu
        )}
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return handlers;
}

const button = (name: string) => screen.queryByRole("button", { name });

describe("MainMenu", () => {
  afterEach(() => {
    sessionStorage.clear();
    localStorage.clear();
    vi.unstubAllGlobals();
  });

  // T-0932: a running solo game keeps network mode, but nobody can join it.
  it.each([
    [true, "Network lobby open"],
    [false, "Local server"],
  ])("network mode with lobby_open %s says %s", (lobby_open, label) => {
    setup({ network: true, authenticated: true, player_id: "p1", host: true, lobby_open });
    expect(screen.getByText(label)).toBeInTheDocument();
  });

  // T-0837: local mode keeps the profile chip exactly as before — a disabled
  // "Sign in", and no account request at all.
  it("local mode: profile chip is unchanged and asks for no account", async () => {
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string) => {
        calls.push(path);
        return Promise.resolve(new Response("{}", { status: 200 }));
      }),
    );
    setup({ network: false, authenticated: true, player_id: null, host: true });
    expect(screen.getByText("Guest")).toBeVisible();
    expect(button("Sign in")).toBeDisabled();
    await waitFor(() => expect(screen.getByText("Local profile")).toBeVisible());
    expect(calls.filter((path) => path === "/bot/account/me")).toEqual([]);
  });

  // T-0837: public mode shows the account nick and a working logout.
  it("public mode: profile chip shows the account nick and logs out to /login", async () => {
    const calls: { path: string; init?: RequestInit }[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((path: string, init?: RequestInit) => {
        calls.push({ path, init });
        return Promise.resolve(
          new Response(JSON.stringify({ ok: true }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }),
    );
    setup(
      { network: true, authenticated: false, player_id: null, host: false, public: true },
      {
        account: { id: 5, nick: "Alice", admin: false, blocked: false },
        probe: true,
      },
    );
    expect(screen.getByText("Alice")).toBeVisible();
    expect(screen.getByText("Signed in")).toBeVisible();
    const logoutButton = screen.getByRole("button", { name: "Log out" });
    fireEvent.click(logoutButton);
    fireEvent.click(logoutButton);
    expect(await screen.findByRole("heading", { name: "Login home" })).toBeVisible();
    expect(
      calls.filter((c) => c.path === "/bot/account/logout").length,
    ).toBeGreaterThanOrEqual(1);
  });

  // T-0837 attempt 3: public mode gets the way back to the tables lobby.
  it("public mode with an account: the Lobby entry opens /lobby (local mode has none)", async () => {
    setup(
      { network: true, authenticated: false, player_id: null, host: false, public: true, account: true },
      {
        account: { id: 5, nick: "Alice", admin: false, blocked: false },
        probe: true,
      },
    );
    fireEvent.click(screen.getByRole("button", { name: "Lobby" }));
    expect(await screen.findByRole("heading", { name: "Lobby home" })).toBeVisible();
  });

  // T-0837 attempt 4: without an account there is no Lobby entry to offer.
  it("public mode without an account: no Lobby entry", () => {
    setup(
      { network: true, authenticated: false, player_id: null, host: false, public: true, account: false },
      { account: null, probe: true },
    );
    expect(screen.queryByRole("button", { name: "Lobby" })).toBeNull();
  });

  it("local mode: no Lobby entry in the menu", () => {
    setup({ network: false, authenticated: true, player_id: null, host: true });
    expect(screen.queryByRole("button", { name: "Lobby" })).toBeNull();
  });

  // T-0837: public mode without an account offers a working "Sign in".
  it("public mode without an account: Sign in is enabled and opens /login", async () => {
    setup(
      { network: true, authenticated: false, player_id: null, host: false, public: true },
      { account: null, probe: true },
    );
    const signIn = screen.getByRole("button", { name: "Sign in" });
    expect(signIn).toBeEnabled();
    fireEvent.click(signIn);
    expect(await screen.findByRole("heading", { name: "Login home" })).toBeVisible();
  });

  it("gives the host everything", () => {
    setup({ network: false, authenticated: true, player_id: null, host: true });
    for (const name of ["Play", "Training game", "Load game", "How to play", "Rules", "Components", "What's new", "Settings"]) {
      expect(button(name)).toBeEnabled();
    }
  });

  // T-0480 attempt 2: "What's new" is a menu entry to /news; the Faction Codex
  // stays only on its Learn tile, so the menu must not duplicate it as a button.
  it("opens What's new from the menu, without a duplicate Faction Codex button", () => {
    const { onNews } = setup({ network: false, authenticated: true, player_id: null, host: true });
    expect(button("Faction Codex")).toBeNull();
    fireEvent.click(button("What's new")!);
    expect(onNews).toHaveBeenCalled();
  });

  // T-0483 attempt 2: the "New" badge flags unseen news and hides once seen.
  it("badges What's new as New while news is unseen in this browser", () => {
    setup({ network: false, authenticated: true, player_id: null, host: true });
    expect(within(button("What's new")!).getByText("New")).toBeVisible();
  });

  it("shows no New badge on What's new once the news is marked seen", () => {
    markWhatsNewSeen();
    setup({ network: false, authenticated: true, player_id: null, host: true });
    expect(button("What's new")).toBeEnabled();
    expect(within(button("What's new")!).queryByText("New")).toBeNull();
  });

  it("starts a training game from the menu", () => {
    const { onTraining } = setup({ network: false, authenticated: true, player_id: null, host: true });
    fireEvent.click(button("Training game")!);
    expect(onTraining).toHaveBeenCalled();
  });

  it("shows a visitor the same menu instead of a join form", () => {
    const { onPlay } = setup({ network: true, authenticated: false, player_id: null, host: false });
    for (const name of ["Play", "How to play", "Rules", "Components", "Settings"]) {
      expect(button(name)).toBeEnabled();
    }
    expect(button("Training game")).toBeNull();
    expect(button("Load game")).toBeNull();
    expect(button("Back to my game")).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
    fireEvent.click(button("Play")!);
    expect(onPlay).toHaveBeenCalled();
  });

  it("brings a visitor back to the lobby or the game they are in", () => {
    const lobby = { network: true, authenticated: true, player_id: null, host: false, name: "Olek" };
    const first = setup(lobby);
    fireEvent.click(button("Return to lobby")!);
    expect(first.onReturnToLobby).toHaveBeenCalled();
  });

  it("prefers the running game over the lobby", () => {
    const { onContinue } = setup({ network: true, authenticated: true, player_id: "p2", host: false });
    expect(button("Return to lobby")).toBeNull();
    fireEvent.click(button("Return to game")!);
    expect(onContinue).toHaveBeenCalled();
  });

  it("offers the way home only when the visitor came from their own copy", () => {
    sessionStorage.setItem("custodian.home", "http://localhost:8000");
    setup({ network: true, authenticated: false, player_id: null, host: false });
    expect(button("Back to my game")).toBeEnabled();
  });

  // T-0069: the server status lives in the footer, which is drawn after (below) the
  // navigation — never inside it, so it cannot be laid over the last menu entry.
  it("keeps the server status in the footer, below the last menu entry", () => {
    setup({ network: false, authenticated: true, player_id: null, host: true });
    const nav = screen.getByRole("navigation", { name: "Main menu" });
    const footer = screen.getByRole("contentinfo");
    expect(nav.contains(footer)).toBe(false);
    expect(nav.compareDocumentPosition(footer) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(footer).getByText("Local server")).toBeInTheDocument();
    expect(within(nav).queryByText("Local server")).toBeNull();
    // The compact rules for short screens shrink the rows ending with Settings.
    const entries = within(nav).getAllByRole("button");
    expect(entries[entries.length - 1]).toHaveAccessibleName("Settings");
  });

  // The visitor's menu is shorter but the same footer rule applies.
  it("keeps the status in the footer for a visitor too", () => {
    setup({ network: true, authenticated: false, player_id: null, host: false });
    const nav = screen.getByRole("navigation", { name: "Main menu" });
    const footer = screen.getByRole("contentinfo");
    expect(nav.compareDocumentPosition(footer) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(within(footer).getByText("Connected to host")).toBeInTheDocument();
    expect(within(nav).queryByText("Connected to host")).toBeNull();
  });

  it("describes the PAX switch truthfully: off by default (T-0743)", () => {
    setup({ network: false, authenticated: true, player_id: null, host: true });
    const section = screen.getByRole("region", { name: "Expansions (DLC)" });
    expect(within(section).getByRole("switch", { name: "PAX" })).not.toBeChecked();
    expect(
      within(section).getByText(
        "Pact of Amended eXpansions is a fan-made expansion for Twilight Imperium 4. It adds new factions, units, and mechanics to the game, as well as a rebalance of the base game.",
      ),
    ).toBeInTheDocument();
    expect(within(section).queryByText(/On by default/)).toBeNull();
  });

  // T-0744: the expansion is visible from the top of the menu: its region comes before the
  // nav and the Learn tiles (in the hero, not under it), names PAX 1.1 and its state, and
  // holds the only PAX switch on the page.
  it("shows PAX 1.1, its state and the one switch above the nav (T-0744)", () => {
    useSettingsStore.getState().updateSettings({ paxDefault: false });
    setup({ network: false, authenticated: true, player_id: null, host: true });
    const section = screen.getByRole("region", { name: "Expansions (DLC)" });
    const nav = screen.getByRole("navigation", { name: "Main menu" });
    const learn = screen.getByRole("link", { name: /Faction Codex/ });
    expect(section.compareDocumentPosition(nav) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(section.compareDocumentPosition(learn) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const tile = within(section).getByRole("group", { name: `${PAX_VERSION_LABEL} expansion` });
    expect(within(tile).getByText(PAX_VERSION_LABEL)).toBeVisible();
    expect(within(tile).getByText("Off")).toBeVisible();
    expect(within(tile).getByText("Expansion")).toBeVisible();
    expect(screen.getAllByRole("switch", { name: "PAX" })).toHaveLength(1);
  });

  it("shows a guest the same PAX strip at the top of the menu", () => {
    setup({ network: true, authenticated: false, player_id: null, host: false });
    const section = screen.getByRole("region", { name: "Expansions (DLC)" });
    expect(within(section).getByRole("switch", { name: "PAX" })).toBeInTheDocument();
  });

  // T-0080: one plain PAX switch in "Expansions (DLC)" sets the default for new games.
  it("toggles the PAX default from the Expansions (DLC) section", async () => {
    vi.stubGlobal("PointerEvent", MouseEvent);
    useSettingsStore.getState().updateSettings({ paxDefault: false });
    setup({ network: false, authenticated: true, player_id: null, host: true });
    const section = screen.getByRole("region", { name: "Expansions (DLC)" });
    const pax = within(section).getByRole("switch", { name: "PAX" });
    expect(pax).not.toBeChecked();
    await userEvent.setup().click(pax);
    expect(useSettingsStore.getState().settings.paxDefault).toBe(true);
    vi.unstubAllGlobals();
    useSettingsStore.getState().updateSettings({ paxDefault: false });
  });

  // T-0538: the numbers row is gone (setup presets factions + saves, which
  // used to feed it); the three Learn tiles still link below the hero.
  it("shows no stats row and the three Learn tile links", () => {
    setup({ network: false, authenticated: true, player_id: null, host: true });
    expect(screen.queryByRole("list", { name: "Game at a glance" })).toBeNull();
    expect(screen.queryByText(/playable factions/)).toBeNull();
    expect(screen.queryByText(/lobbies on the network/)).toBeNull();
    expect(screen.queryByText(/saved games/)).toBeNull();

    expect(screen.getByRole("link", { name: /Rules/ })).toHaveAttribute("href", "/rules");
    expect(screen.getByRole("link", { name: /Faction Codex/ })).toHaveAttribute("href", "/codex");
    expect(screen.getByRole("link", { name: /How a round works/ })).toHaveAttribute(
      "href",
      "/round",
    );
  });

  // T-0479: with no saves the host gets the saga invitation under the hero
  // (Play / Training under their own names, so the nav locators stay unique).
  it("invites the host to begin a saga when there are no saves", () => {
    const { onPlay, onTraining } = setup({ network: false, authenticated: true, player_id: null, host: true });
    expect(screen.getByRole("heading", { name: "Your saga has not begun" })).toBeInTheDocument();
    fireEvent.click(button("Play a new game")!);
    expect(onPlay).toHaveBeenCalled();
    fireEvent.click(button("Start a training game")!);
    expect(onTraining).toHaveBeenCalled();
  });

  // T-0479: a guest sees no saga card at all (saves are HostOnly — the invitation
  // would point at somebody else's saves).
  it("shows no saga card to a guest", () => {
    setup({ network: true, authenticated: false, player_id: null, host: false });
    expect(screen.queryByRole("heading", { name: "Your saga has not begun" })).toBeNull();
    expect(screen.queryByRole("region", { name: "Your saga" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Play a new game" })).toBeNull();
  });

  // T-0538: the transmission has no channel controls at all — factions
  // simply rotate on their own, so no arrows hide under the nav either.
  it("has no transmission channel controls", () => {
    setup({ network: false, authenticated: true, player_id: null, host: true });
    const nav = screen.getByRole("navigation", { name: "Main menu" });
    expect(within(nav).queryByRole("button", { name: "Next channel" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Next channel" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Previous channel" })).toBeNull();
    expect(screen.queryByRole("button", { name: /auto-advance/ })).toBeNull();
  });
});
