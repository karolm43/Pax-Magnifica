import { StrictMode } from "react";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { GameSetup, GameSetupHome } from "@/entities/data/types";
import { setVariantData } from "@/entities/lookup/variantData";
import { GameSetupOverlay } from "./GameSetupOverlay";

const mocks = vi.hoisted(() => ({
  setupHome: vi.fn(),
  setupSecret: vi.fn(),
  setupSkip: vi.fn(),
}));

const state = vi.hoisted(() => ({
  setup: null as GameSetup | null,
  objectives: [] as { key: string; revealed: boolean }[],
  network: false,
  playerId: null as string | null,
  host: false,
  skipPhases: false,
  startingUnits: [] as { base_type: string; count: number; placement: string }[],
  factionCalls: [] as (string | null)[],
}));

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({
    data: { phase: "action", activePlayer: "red", setup: state.setup },
    isPending: false,
  }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({
    setupHome: mocks.setupHome,
    setupSecret: mocks.setupSecret,
    setupSkip: mocks.setupSkip,
  }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [],
    objectives: { stage1Objectives: state.objectives },
  }),
}));
vi.mock("@/api/useNewGame", () => ({
  useFaction: (id: string | null) => {
    state.factionCalls.push(id);
    return { data: id ? { id, starting_units: state.startingUnits } : undefined };
  },
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({
    data: {
      network: state.network,
      authenticated: true,
      player_id: state.playerId,
      host: state.host,
    },
  }),
}));
vi.mock("@/state/appStore", () => ({
  useSettingsStore: (selector: (s: { settings: { skipPhases: boolean } }) => unknown) =>
    selector({ settings: { skipPhases: state.skipPhases } }),
}));
vi.mock("@/domains/player/components/PlanetCard", () => ({
  PlanetCard: ({ planetId }: { planetId: string }) => (
    <span data-planet={planetId}>{planetId}</span>
  ),
}));
vi.mock("@/shared/ui/Unit", () => ({
  Unit: ({ unitType }: { unitType: string }) => <span data-unit={unitType} />,
}));

function home(over: Partial<GameSetupHome> = {}): GameSetupHome {
  return {
    planets: [
      { id: "jord", name: "Jord" },
      { id: "tequran", name: "Tequ'ran" },
    ],
    placement: {
      jord: { infantry: 2, mech: 0, pds: 1, spacedock: 1 },
      tequran: { infantry: 1, mech: 1, pds: 0, spacedock: 0 },
    },
    spaceOnly: ["carrier"],
    placementKeys: ["infantry", "mech", "pds", "spacedock"],
    structureLimits: { pds: 2, spacedock: 1 },
    techOptions: ["amd", "gd"],
    techAmount: 1,
    techChosen: [],
    ready: false,
    ...over,
  };
}

function setupState(over: Partial<GameSetup> = {}): GameSetup {
  return {
    stage: "HOME",
    speakerId: "p1",
    chooserId: "p1",
    pending: ["p1"],
    simultaneous: false,
    candidatesFor: "p1",
    players: [
      { id: "p1", name: "Alice", color: "red", faction: "sol", isBot: false, chosen: false },
      { id: "p2", name: "Bob", color: "blue", faction: "hacan", isBot: false, chosen: false },
    ],
    candidates: ["ans", "btgk"],
    home: home(),
    ready: [],
    ...over,
  };
}

function renderOverlay() {
  return render(
    <MemoryRouter>
      <GameSetupOverlay />
    </MemoryRouter>,
  );
}

function passGate(name: string) {
  fireEvent.click(screen.getByRole("button", { name: `I'm ${name} — show my setup` }));
}

function pickFirstTech() {
  fireEvent.click(screen.getAllByRole("button", { name: /^Pick / })[0]);
}

function pickFirstSecret() {
  fireEvent.click(
    screen.getAllByRole("button", { name: /^Secret objective: / })[0],
  );
}

beforeEach(() => {
  mocks.setupHome.mockReset().mockResolvedValue(undefined);
  mocks.setupSecret.mockReset().mockResolvedValue(undefined);
  mocks.setupSkip.mockReset().mockResolvedValue(undefined);
  state.setup = setupState();
  state.objectives = [];
  state.network = false;
  state.playerId = null;
  state.host = false;
  state.skipPhases = false;
  state.startingUnits = [];
  state.factionCalls = [];
});

describe("GameSetupOverlay", () => {
  it("asks for the faction only while the HOME setup is on screen (T-0924)", () => {
    // No setup open: nothing rendered, no faction query.
    state.setup = null;
    const view = renderOverlay();
    expect(state.factionCalls).toEqual([]);
    view.unmount();

    // A legacy setup stage shows the older-flow note, not Home setup: no query.
    state.setup = setupState({ stage: "CUSTODIANS" });
    renderOverlay();
    expect(screen.getByText(/older setup flow/)).toBeVisible();
    expect(state.factionCalls).toEqual([]);
    cleanup();

    // HOME behind the pass-screen gate: the home panel is not shown yet.
    state.setup = setupState();
    renderOverlay();
    expect(screen.getByRole("button", { name: "I'm Alice — show my setup" })).toBeVisible();
    expect(state.factionCalls).toEqual([]);

    // The home panel appears: now the subject's faction is asked for, once.
    passGate("Alice");
    expect(state.factionCalls).toEqual(["sol"]);
  });

  it("shows the ships in space with counts from the faction's starting fleet (T-0924)", () => {
    state.startingUnits = [
      { base_type: "carrier", count: 2, placement: "SPACE" },
      { base_type: "cruiser", count: 1, placement: "SPACE" },
      { base_type: "fighter", count: 2, placement: "SPACE" },
      { base_type: "infantry", count: 4, placement: "PLANET" },
    ];
    state.setup = setupState({
      home: home({ spaceOnly: ["carrier", "cruiser", "fighter"] }),
    });
    renderOverlay();
    passGate("Alice");

    const ships = within(screen.getByRole("list", { name: "Ships in space" }));
    expect(ships.getByText("2 Carrier")).toBeVisible();
    expect(ships.getByText("1 Cruiser")).toBeVisible();
    expect(ships.getByText("2 Fighter")).toBeVisible();
  });

  it("under StrictMode sends no setup request on mount and exactly one of each on Ready", async () => {
    render(
      <StrictMode>
        <MemoryRouter>
          <GameSetupOverlay />
        </MemoryRouter>
      </StrictMode>,
    );

    expect(mocks.setupHome).not.toHaveBeenCalled();
    expect(mocks.setupSecret).not.toHaveBeenCalled();
    expect(mocks.setupSkip).not.toHaveBeenCalled();

    passGate("Alice");
    pickFirstSecret();
    pickFirstTech();
    fireEvent.click(screen.getByRole("button", { name: "Ready" }));

    await waitFor(() => expect(mocks.setupSecret).toHaveBeenCalledTimes(1));
    expect(mocks.setupHome).toHaveBeenCalledTimes(1);
  });

  it("keeps Ready disabled until tech, placement and secret are valid, then sends home then secret", async () => {
    const order: string[] = [];
    mocks.setupHome.mockImplementation(() => {
      order.push("home");
      return Promise.resolve();
    });
    mocks.setupSecret.mockImplementation(() => {
      order.push("secret");
      return Promise.resolve();
    });
    renderOverlay();
    passGate("Alice");

    const ready = () => screen.getByRole("button", { name: "Ready" });
    expect(ready()).toBeDisabled();
    expect(ready()).toHaveAccessibleDescription("Choose a secret objective to keep.");

    // Secret picked, starting technology still missing.
    pickFirstSecret();
    expect(ready()).toBeDisabled();
    expect(ready()).toHaveAccessibleDescription(/starting technolog/i);

    // Starting technology picked -> everything valid.
    pickFirstTech();
    expect(ready()).toBeEnabled();
    expect(ready()).not.toHaveAttribute("aria-describedby");

    // Move an infantry between home planets: total must stay exact.
    fireEvent.click(
      screen.getByRole("button", { name: "Remove Infantry from Jord" }),
    );
    expect(ready()).toBeDisabled();
    expect(ready()).toHaveAccessibleDescription(/still to place/);
    fireEvent.click(
      screen.getByRole("button", { name: "Add Infantry to Tequ'ran" }),
    );
    expect(ready()).toBeEnabled();

    fireEvent.click(ready());
    await waitFor(() => expect(order).toEqual(["home", "secret"]));
    expect(mocks.setupHome).toHaveBeenCalledWith(
      "p1",
      {
        jord: { infantry: 1, mech: 0, pds: 1, spacedock: 1 },
        tequran: { infantry: 2, mech: 1, pds: 0, spacedock: 0 },
      },
      ["amd"],
    );
    expect(mocks.setupSecret).toHaveBeenCalledWith("p1", "ans");
  });

  it("in a network game shows only the viewer's home and secret block, then the waiting list", () => {
    state.network = true;
    state.playerId = "p1";
    state.setup = setupState({
      simultaneous: true,
      candidatesFor: "p1",
      pending: ["p1"],
    });
    const view = renderOverlay();

    expect(
      screen.queryByRole("button", { name: /show my setup/ }),
    ).toBeNull();
    expect(screen.getByRole("heading", { name: "Your home" })).toBeVisible();
    expect(
      screen.getByRole("heading", { name: "Secret objective" }),
    ).toBeVisible();

    // Alice clicked Ready on the server; Bob is still setting up.
    state.setup = setupState({
      simultaneous: true,
      candidatesFor: null,
      candidates: [],
      pending: ["p2"],
      ready: ["p1"],
      home: home({ ready: true }),
    });
    view.rerender(
      <MemoryRouter>
        <GameSetupOverlay />
      </MemoryRouter>,
    );

    expect(screen.getByText(/You are ready\. Waiting for:/)).toBeVisible();
    const waiting = screen.getByRole("list", { name: "Waiting for players" });
    expect(within(waiting).getByText("Bob")).toBeVisible();
    expect(within(waiting).queryByText("Alice")).toBeNull();
    expect(screen.queryByRole("button", { name: "Ready" })).toBeNull();
  });

  it("shows one person against bots their own setup at once, without the pass-screen gate (T-0932)", () => {
    const [alice, bob] = setupState().players;
    state.setup = setupState({
      players: [alice, { ...bob, isBot: true, chosen: true }],
      ready: ["p2"],
    });
    renderOverlay();

    expect(screen.queryByRole("button", { name: /show my setup/ })).toBeNull();
    expect(screen.getByRole("region", { name: "Your home" })).toBeVisible();
    expect(screen.getByRole("region", { name: "Secret objective" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Ready" })).toBeDisabled();
  });

  it.each([
    ["a guest", false],
    ["a guest whose seat a bot covers", true],
  ])("keeps the gate for a network host without a seat before the setup of %s (T-0932)", (_who, covered) => {
    const [alice, bob] = setupState().players;
    state.network = true;
    state.host = true;
    state.setup = setupState({
      players: [{ ...alice, isBot: covered }, { ...bob, isBot: true, chosen: true }],
      ready: ["p2"],
    });
    renderOverlay();

    expect(screen.getByRole("button", { name: "I'm Alice — show my setup" })).toBeVisible();
    expect(screen.queryByRole("region", { name: "Your home" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Secret objective: / })).toBeNull();
  });

  it("hands the single screen to the next player behind the pass-screen gate", () => {
    const view = renderOverlay();

    expect(
      screen.getByRole("button", { name: "I'm Alice — show my setup" }),
    ).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Your home" })).toBeNull();
    passGate("Alice");
    expect(screen.getByRole("heading", { name: "Your home" })).toBeVisible();

    // Alice is ready; the payload now describes Bob (the next chooser).
    state.setup = setupState({
      chooserId: "p2",
      pending: ["p2"],
      candidatesFor: "p2",
      candidates: ["csl", "dtgs"],
      home: home(),
      ready: ["p1"],
      players: [
        { id: "p1", name: "Alice", color: "red", faction: "sol", isBot: false, chosen: true },
        { id: "p2", name: "Bob", color: "blue", faction: "hacan", isBot: false, chosen: false },
      ],
    });
    view.rerender(
      <MemoryRouter>
        <GameSetupOverlay />
      </MemoryRouter>,
    );

    expect(
      screen.getByRole("button", { name: "I'm Bob — show my setup" }),
    ).toBeVisible();
    expect(screen.queryByRole("heading", { name: "Your home" })).toBeNull();
    passGate("Bob");
    expect(screen.getByRole("heading", { name: "Your home" })).toBeVisible();
  });

  it("after setup turns null shows the Custodians token and the two revealed objectives; Begin closes it", () => {
    state.objectives = [
      { key: "corner", revealed: false },
      { key: "develop", revealed: false },
    ];
    const view = renderOverlay();
    expect(screen.getByRole("dialog", { name: "Game setup" })).toBeVisible();

    state.setup = null;
    state.objectives = [
      { key: "corner", revealed: true },
      { key: "develop", revealed: true },
    ];
    view.rerender(
      <MemoryRouter>
        <GameSetupOverlay />
      </MemoryRouter>,
    );

    expect(
      screen.getByRole("heading", { name: "Public objectives" }),
    ).toBeVisible();
    expect(
      screen.getByRole("img", { name: "Custodians token" }),
    ).toBeVisible();
    expect(screen.getByText(/lands on Mecatol Rex/)).toBeVisible();

    const stage1 = screen.getByRole("region", { name: "Stage I objectives" });
    const cards = within(stage1).getAllByRole("article");
    expect(cards).toHaveLength(2);
    expect(cards[0].firstElementChild).toHaveStyle({ animationDelay: "1s" });
    expect(cards[1].firstElementChild).toHaveStyle({ animationDelay: "1.45s" });
    expect(within(stage1).getByText("Corner the Market")).toBeVisible();
    expect(within(stage1).getByText("Develop Weaponry")).toBeVisible();
    expect(within(stage1).getAllByText("1 VP")).toHaveLength(2);
    // T-0596: the open cards are the objectives panel's own card; the other eight stay as
    // two short face-down piles (3 Stage I + 5 Stage II).
    expect(within(stage1).getAllByText("Stage I objective")).toHaveLength(2);
    expect(within(stage1).getByText("3 face down")).toBeVisible();
    const stage2 = screen.getByRole("region", { name: "Stage II objectives" });
    expect(within(stage2).getByText("5 face down")).toBeVisible();
    expect(screen.queryByRole("img", { name: "Hidden objective" })).toBeNull();

    fireEvent.click(
      screen.getByRole("button", { name: "Begin the Strategy Phase" }),
    );
    expect(screen.queryByRole("dialog", { name: "Game setup" })).toBeNull();
  });

  it("reveal shows a variant-only Stage I objective (PAX bsp_*) with name, text and VP", () => {
    setVariantData({
      variants: ["pax"],
      badges: {},
      decks: {},
      entries: {
        public_objectives: {
          bsp_test_reveal: {
            alias: "bsp_test_reveal",
            name: "Chart the Rift",
            phase: "Status",
            text: "Have ships in 2 systems that contain a rift.",
            points: 1,
            source: "pax",
          },
        },
      },
    });
    try {
      state.objectives = [];
      const view = renderOverlay();
      state.setup = null;
      state.objectives = [
        { key: "bsp_test_reveal", revealed: true },
        { key: "corner", revealed: true },
      ];
      view.rerender(
        <MemoryRouter>
          <GameSetupOverlay />
        </MemoryRouter>,
      );

      const stage1 = screen.getByRole("region", { name: "Stage I objectives" });
      expect(within(stage1).getByText("Chart the Rift")).toBeVisible();
      expect(
        within(stage1).getByText("Have ships in 2 systems that contain a rift."),
      ).toBeVisible();
      expect(within(stage1).getByText("Corner the Market")).toBeVisible();
      expect(within(stage1).getAllByText("1 VP")).toHaveLength(2);
      expect(within(stage1).getAllByText("Stage I objective")).toHaveLength(2);
    } finally {
      setVariantData(null);
    }
  });

  it("legacy save: the host can always skip setup even with skipPhases off", async () => {
    state.network = true;
    state.playerId = "p1";
    state.host = true;
    state.skipPhases = false;
    state.setup = setupState({ stage: "CUSTODIANS" });
    renderOverlay();

    const skip = screen.getByRole("button", { name: "Skip setup (random)" });
    expect(skip).toBeEnabled();
    fireEvent.click(skip);
    await waitFor(() => expect(mocks.setupSkip).toHaveBeenCalledTimes(1));
  });

  it("legacy save: a non-host sees an honest waiting message instead of the skip button", () => {
    state.network = true;
    state.playerId = "p2";
    state.host = false;
    state.skipPhases = true;
    state.setup = setupState({ stage: "CUSTODIANS" });
    renderOverlay();

    expect(
      screen.queryByRole("button", { name: "Skip setup (random)" }),
    ).toBeNull();
    expect(
      screen.getByText(/Waiting for the host to finish setup/),
    ).toBeVisible();
  });

  it("resets the reveal after a new setup starts in the same mount", () => {
    state.objectives = [{ key: "corner", revealed: true }];
    const view = renderOverlay();

    state.setup = null;
    view.rerender(
      <MemoryRouter>
        <GameSetupOverlay />
      </MemoryRouter>,
    );
    expect(
      screen.getByRole("heading", { name: "Public objectives" }),
    ).toBeVisible();
    fireEvent.click(
      screen.getByRole("button", { name: "Begin the Strategy Phase" }),
    );
    expect(screen.queryByRole("dialog", { name: "Game setup" })).toBeNull();

    // A new setup starts in the same mount.
    state.setup = setupState();
    state.objectives = [];
    view.rerender(
      <MemoryRouter>
        <GameSetupOverlay />
      </MemoryRouter>,
    );
    expect(screen.getByRole("dialog", { name: "Game setup" })).toBeVisible();

    // ...and when it ends, the reveal is shown again instead of staying dismissed.
    state.setup = null;
    state.objectives = [{ key: "develop", revealed: true }];
    view.rerender(
      <MemoryRouter>
        <GameSetupOverlay />
      </MemoryRouter>,
    );
    expect(
      screen.getByRole("heading", { name: "Public objectives" }),
    ).toBeVisible();
  });

  it("does not show the reveal when the client never saw setup active", () => {
    state.setup = null;
    state.objectives = [{ key: "corner", revealed: true }];
    renderOverlay();
    expect(screen.queryByRole("dialog", { name: "Game setup" })).toBeNull();
  });
});
