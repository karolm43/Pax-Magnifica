import { StrictMode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import type { PlayerData } from "@/entities/data/types";
import { setVariantData } from "@/entities/lookup/variantData";
import { FactionSheet } from "@/domains/player/components/PlayerTab/board/FactionSheet";
import { FactionBriefing, FactionBriefingAutoOpen } from "./FactionBriefing";
import { BRIEFING_SHOWN_KEY } from "./useBriefingAutoOpen";
import { useBriefingStore } from "./briefingStore";

const meState = vi.hoisted(() => ({
  value: undefined as
    | { network?: boolean; player_id?: string | null }
    | undefined,
}));
const userState = vi.hoisted(() => ({
  value: undefined as { discord_id?: string } | null | undefined,
}));
const gameState = vi.hoisted(() => ({
  players: [] as PlayerData[],
}));

vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: meState.value }),
}));
vi.mock("@/api/auth/useUser", () => ({
  useUser: () => ({ user: userState.value }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameContext: () => undefined,
  useGameData: () => ({ playerData: gameState.players }),
  useDecalOverrides: () => ({ decalOverrides: {} }),
}));

const makeFaction = (patch: Partial<FactionInfo>): FactionInfo => ({
  id: "sol",
  name: "Federation of Sol",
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
  commodities: 4,
  complexity: "Medium",
  breakthrough: null,
  starting_units: [],
  ...patch,
});

const makePlayer = (patch: Partial<PlayerData>): PlayerData =>
  ({
    discordId: "p1",
    color: "red",
    faction: "sol",
    displayName: "Federation of Sol",
    abilities: [],
    unitsOwned: [],
    unitCounts: {},
    leaders: [],
    leaderIDs: [],
    techs: [],
    exhaustedTechs: [],
    notResearchedFactionTechs: [],
    planets: [],
    exhaustedPlanets: [],
    exhaustedPlanetAbilities: [],
    secretsScored: {},
    knownUnscoredSecrets: {},
    relics: [],
    fragments: [],
    neighbors: [],
    unfollowedSCs: [],
    scs: [],
    exhaustedSCs: [],
    totalVps: 0,
    tacticalCC: 3,
    fleetCC: 3,
    strategicCC: 2,
    ccReinf: 8,
    tg: 0,
    commodities: 4,
    commoditiesTotal: 4,
    soCount: 0,
    acCount: 0,
    pnCount: 0,
    resources: 0,
    totResources: 0,
    influence: 0,
    totInfluence: 0,
    optimalResources: 0,
    totOptimalResources: 0,
    optimalInfluence: 0,
    totOptimalInfluence: 0,
    flexValue: 0,
    totFlexValue: 0,
    spaceArmyRes: 0,
    groundArmyRes: 0,
    spaceArmyHealth: 0,
    groundArmyHealth: 0,
    spaceArmyCombat: 0,
    groundArmyCombat: 0,
    controlType: "HUMAN",
    ...patch,
  }) as unknown as PlayerData;

const SOL_BRIEFING = {
  faction: "sol",
  title: "Federation of Sol",
  tagline: "A young republic with a strong fleet.",
  sections: [
    {
      key: "how_you_play",
      heading: "How you play",
      items: [
        { text: "Expand fast with *Orbital Drop*.", source_file: null, source_heading: null },
      ],
    },
    {
      key: "rules_to_remember",
      heading: "Rules to remember",
      items: [
        {
          text: "Orbital Drop lands free infantry.",
          source_file: "F_sol",
          source_heading: "Orbital Drop",
        },
      ],
    },
  ],
};

const HACAN_BRIEFING = {
  faction: "hacan",
  title: "The Emirates of Hacan",
  tagline: "Trade is the strongest currency.",
  sections: [
    {
      key: "how_you_play",
      heading: "How you play",
      items: [{ text: "Sell everything.", source_file: null, source_heading: null }],
    },
  ],
};

const SOL_FACTION = makeFaction({});
const HACAN_FACTION = makeFaction({ id: "hacan", name: "The Emirates of Hacan", commodities: 6 });

const SOL_PLAYER = makePlayer({ discordId: "p1", faction: "sol", displayName: "Sol" });
const HACAN_PLAYER = makePlayer({
  discordId: "p2",
  faction: "hacan",
  color: "blue",
  displayName: "Hacan",
});

type FetchFixtures = {
  briefings: Record<string, unknown>;
  factions: Record<string, unknown>;
  errors?: Record<string, number>;
};

let briefingCalls: string[] = [];

function requestUrl(input: RequestInfo | URL): string {
  if (typeof input === "string") return input;
  if (input instanceof URL) return input.href;
  return input.url;
}

function installFetch(fixtures: FetchFixtures) {
  briefingCalls = [];
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = requestUrl(input);
    const briefing = /\/bot\/factions\/([^/]+)\/briefing$/.exec(url);
    if (briefing) {
      const id = decodeURIComponent(briefing[1]);
      briefingCalls.push(id);
      const errorStatus = fixtures.errors?.[id];
      if (errorStatus !== undefined) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: "Server error" }), {
            status: errorStatus,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      const data = fixtures.briefings[id];
      if (data === undefined) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: "No briefing for that faction yet." }), {
            status: 404,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify(data), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    }
    const faction = /\/bot\/factions\/([^/]+)$/.exec(url);
    if (faction) {
      const id = decodeURIComponent(faction[1]);
      const data = fixtures.factions[id];
      return Promise.resolve(
        new Response(JSON.stringify(data), {
          status: data === undefined ? 404 : 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    }
    return Promise.reject(new Error(`Unexpected fetch: ${url}`));
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function makeClient() {
  return new QueryClient({ defaultOptions: { queries: { retry: false } } });
}

function renderWithProviders(ui: React.ReactNode, client = makeClient()) {
  return {
    client,
    ...render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={[{ pathname: "/game", state: { newGame: true } }]}>
          {ui}
        </MemoryRouter>
      </QueryClientProvider>,
    ),
  };
}

function renderAutoOpen(options: {
  newGame?: boolean;
  strict?: boolean;
  gameId?: string;
  extra?: React.ReactNode;
} = {}) {
  const client = makeClient();
  const { newGame = true, strict = false, gameId = "local", extra } = options;
  const tree = (
    <QueryClientProvider client={client}>
      <MemoryRouter
        initialEntries={[
          newGame
            ? { pathname: "/game", state: { newGame: true } }
            : { pathname: "/game" },
        ]}
      >
        <FactionBriefingAutoOpen gameId={gameId} />
        {extra}
      </MemoryRouter>
    </QueryClientProvider>
  );
  return render(strict ? <StrictMode>{tree}</StrictMode> : tree);
}

beforeEach(() => {
  sessionStorage.clear();
  useBriefingStore.setState({ openFactionId: null });
  meState.value = { network: false, player_id: null };
  userState.value = null;
  gameState.players = [SOL_PLAYER];
});

afterEach(() => {
  vi.unstubAllGlobals();
  setVariantData(null);
  sessionStorage.clear();
  useBriefingStore.setState({ openFactionId: null });
});

describe("FactionBriefing", () => {
  it("removes More below when the briefing fits after a resize", async () => {
    installFetch({ briefings: { sol: SOL_BRIEFING }, factions: { sol: SOL_FACTION } });
    renderWithProviders(<FactionBriefing factionId="sol" onClose={vi.fn()} />);
    const dialog = await screen.findByRole("dialog", { name: "Federation of Sol" });
    const cue = () => within(dialog).queryByRole("button", { name: "More below" });
    const height = vi.spyOn(Element.prototype, "scrollHeight", "get").mockReturnValue(600);
    const viewport = vi.spyOn(Element.prototype, "clientHeight", "get").mockReturnValue(300);
    try {
      act(() => { window.dispatchEvent(new Event("resize")); });
      expect(cue()).toBeVisible();
      viewport.mockReturnValue(600);
      act(() => { window.dispatchEvent(new Event("resize")); });
      expect(cue()).toBeNull();
    } finally {
      height.mockRestore();
      viewport.mockRestore();
    }
  });

  it("renders sections, source labels, inline italics and the faction summary", async () => {
    installFetch({
      briefings: { sol: SOL_BRIEFING },
      factions: { sol: SOL_FACTION },
    });
    const onClose = vi.fn();
    renderWithProviders(<FactionBriefing factionId="sol" onClose={onClose} />);

    const dialog = await screen.findByRole("dialog", { name: "Federation of Sol" });
    const components = within(dialog).getByRole("region", { name: "Faction components" });
    expect(within(components).getByRole("heading", { name: "Faction components" })).toBeVisible();
    expect(within(dialog).getByRole("heading", { name: "How you play" })).toBeVisible();
    expect(within(dialog).getByRole("heading", { name: "Rules to remember" })).toBeVisible();
    expect(
      within(dialog).getByText("Expand fast with", { exact: false }),
    ).toBeInTheDocument();
    expect(within(dialog).getByText("Orbital Drop", { selector: "em" })).toBeInTheDocument();
    expect(
      within(dialog).getByText("Orbital Drop lands free infantry."),
    ).toBeInTheDocument();
    expect(
      within(dialog).getByText("Ruling · Orbital Drop", { exact: true }),
    ).toBeInTheDocument();
    expect(within(dialog).getByText("Complexity: Medium")).toBeVisible();
  });

  it("closes with the Close button and with Escape", async () => {
    installFetch({
      briefings: { sol: SOL_BRIEFING },
      factions: { sol: SOL_FACTION },
    });
    const user = userEvent.setup();
    const onClose = vi.fn();
    renderWithProviders(<FactionBriefing factionId="sol" onClose={onClose} />);
    await screen.findByRole("dialog", { name: "Federation of Sol" });

    await user.click(screen.getByRole("button", { name: "Close" }));
    expect(onClose).toHaveBeenCalledTimes(1);

    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledTimes(2);
  });
});

describe("FactionBriefingAutoOpen", () => {
  it("opens on newGame for the viewer's seat and shows the briefing", async () => {
    installFetch({
      briefings: { sol: SOL_BRIEFING },
      factions: { sol: SOL_FACTION },
    });
    renderAutoOpen();

    const dialog = await screen.findByRole("dialog", { name: "Federation of Sol" });
    expect(within(dialog).getByText("Ruling · Orbital Drop", { exact: true })).toBeInTheDocument();
  });

  it("does not open without newGame and does not request a briefing", async () => {
    const fetchMock = installFetch({
      briefings: { sol: SOL_BRIEFING },
      factions: { sol: SOL_FACTION },
    });
    renderAutoOpen({ newGame: false });

    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 10));
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(briefingCalls).toEqual([]);
    expect(
      fetchMock.mock.calls.some(([input]) => requestUrl(input).includes("/briefing")),
    ).toBe(false);
  });

  it("does not open when the briefing returns 404, and does not retry the 404", async () => {
    installFetch({ briefings: {}, factions: { sol: SOL_FACTION } });
    renderAutoOpen();

    await waitFor(() => expect(briefingCalls).toEqual(["sol"]));
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20));
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(briefingCalls).toEqual(["sol"]);
  });

  it("does not open or crash when the briefing request fails with a server error", async () => {
    installFetch({
      briefings: {},
      errors: { sol: 500 },
      factions: { sol: SOL_FACTION },
    });
    vi.useFakeTimers();
    try {
      renderAutoOpen();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(briefingCalls.length).toBeGreaterThanOrEqual(1);
      expect(screen.queryByRole("dialog")).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("does not auto-open for a network spectator without a seat", async () => {
    meState.value = { network: true, player_id: null };
    installFetch({ briefings: { sol: SOL_BRIEFING }, factions: { sol: SOL_FACTION } });
    renderAutoOpen();

    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20));
    });
    expect(briefingCalls).toEqual([]);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("does not auto-open when the network seat id matches no player", async () => {
    meState.value = { network: true, player_id: "p9" };
    gameState.players = [SOL_PLAYER];
    installFetch({ briefings: { sol: SOL_BRIEFING }, factions: { sol: SOL_FACTION } });
    renderAutoOpen();

    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20));
    });
    expect(briefingCalls).toEqual([]);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("opens for the network viewer's seat even when another human seat comes first", async () => {
    meState.value = { network: true, player_id: "p2" };
    gameState.players = [SOL_PLAYER, HACAN_PLAYER];
    installFetch({
      briefings: { sol: SOL_BRIEFING, hacan: HACAN_BRIEFING },
      factions: { sol: SOL_FACTION, hacan: HACAN_FACTION },
    });
    renderAutoOpen();

    const dialog = await screen.findByRole("dialog", { name: "The Emirates of Hacan" });
    expect(within(dialog).getByRole("heading", { name: "How you play" })).toBeVisible();
    expect(briefingCalls).toEqual(["hacan"]);
  });

  it("closes the window from the footer Close button under StrictMode", async () => {
    installFetch({
      briefings: { sol: SOL_BRIEFING },
      factions: { sol: SOL_FACTION },
    });
    const user = userEvent.setup();
    renderAutoOpen({ strict: true });
    const dialog = await screen.findByRole("dialog", { name: "Federation of Sol" });

    await user.click(within(dialog).getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(useBriefingStore.getState().openFactionId).toBeNull();
  });

  it("opens once and makes a single request under React StrictMode", async () => {
    installFetch({
      briefings: { sol: SOL_BRIEFING },
      factions: { sol: SOL_FACTION },
    });
    renderAutoOpen({ strict: true });

    const dialog = await screen.findByRole("dialog", { name: "Federation of Sol" });
    expect(dialog).toBeVisible();
    expect(screen.getAllByRole("dialog")).toHaveLength(1);
    expect(briefingCalls).toEqual(["sol"]);
    expect(JSON.parse(sessionStorage.getItem(BRIEFING_SHOWN_KEY) ?? "[]")).toHaveLength(1);
  });

  it("does not reopen after a reload with the same arrival (newGame still in history)", async () => {
    installFetch({
      briefings: { sol: SOL_BRIEFING },
      factions: { sol: SOL_FACTION },
    });
    const user = userEvent.setup();
    const first = renderAutoOpen();
    await screen.findByRole("dialog", { name: "Federation of Sol" });
    await user.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    first.unmount();
    useBriefingStore.setState({ openFactionId: null });

    // Same history entry / key and still `newGame: true`, as after reloading the page.
    renderAutoOpen();
    await waitFor(() => expect(briefingCalls.length).toBeGreaterThanOrEqual(2));
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20));
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(useBriefingStore.getState().openFactionId).toBeNull();
  });

  it("sits above the setup window and closing it reveals the setup window", async () => {
    installFetch({
      briefings: { sol: SOL_BRIEFING },
      factions: { sol: SOL_FACTION },
    });
    const user = userEvent.setup();
    renderAutoOpen({
      extra: (
        <div role="dialog" aria-label="Game setup">
          Setup window
        </div>
      ),
    });

    const briefing = await screen.findByRole("dialog", { name: "Federation of Sol" });
    const backdrop = document.querySelector<HTMLElement>(".ds-modal-backdrop");
    expect(backdrop).not.toBeNull();
    expect(backdrop?.style.zIndex).toBe("var(--z-faction-briefing)");
    // The modal makes the setup window behind it inert until it closes.
    expect(screen.queryByRole("dialog", { name: "Game setup" })).toBeNull();

    await user.click(within(briefing).getByRole("button", { name: "Close" }));
    await waitFor(() =>
      expect(screen.queryByRole("dialog", { name: "Federation of Sol" })).toBeNull(),
    );
    expect(screen.getByRole("dialog", { name: "Game setup" })).toBeVisible();
  });

  it("clears the open briefing when the mount point unmounts", async () => {
    installFetch({
      briefings: { sol: SOL_BRIEFING },
      factions: { sol: SOL_FACTION },
    });
    const first = renderAutoOpen();
    await screen.findByRole("dialog", { name: "Federation of Sol" });
    expect(useBriefingStore.getState().openFactionId).toBe("sol");

    first.unmount();
    await waitFor(() => expect(useBriefingStore.getState().openFactionId).toBeNull());

    // Next game / loaded save: no stale briefing reopens.
    renderAutoOpen({ newGame: false });
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20));
    });
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("clears the open briefing when the game id changes", async () => {
    installFetch({
      briefings: { sol: SOL_BRIEFING },
      factions: { sol: SOL_FACTION },
    });
    const client = makeClient();
    const tpl = (gameId: string) => (
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={[{ pathname: "/game", state: { newGame: true } }]}>
          <FactionBriefingAutoOpen gameId={gameId} />
        </MemoryRouter>
      </QueryClientProvider>
    );
    const view = render(tpl("local"));
    await screen.findByRole("dialog", { name: "Federation of Sol" });

    view.rerender(tpl("next-game"));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(useBriefingStore.getState().openFactionId).toBeNull();
  });
});

describe("FactionSheet Briefing button", () => {
  it("opens the briefing window from the sheet and returns focus to the button", async () => {
    installFetch({
      briefings: { sol: SOL_BRIEFING },
      factions: { sol: SOL_FACTION },
    });
    const user = userEvent.setup();
    renderAutoOpen({ newGame: false, extra: <FactionSheet player={SOL_PLAYER} /> });

    const button = await screen.findByRole("button", { name: "Briefing" });
    await user.click(button);
    const dialog = await screen.findByRole("dialog", { name: "Federation of Sol" });
    expect(within(dialog).getByRole("heading", { name: "How you play" })).toBeVisible();

    await user.click(within(dialog).getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(button));
  });

  it("hides the Briefing button when the faction has no briefing (404)", async () => {
    installFetch({ briefings: {}, factions: { sol: SOL_FACTION } });
    renderAutoOpen({ newGame: false, extra: <FactionSheet player={SOL_PLAYER} /> });

    await waitFor(() => expect(briefingCalls).toEqual(["sol"]));
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20));
    });
    expect(screen.queryByRole("button", { name: "Briefing" })).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
