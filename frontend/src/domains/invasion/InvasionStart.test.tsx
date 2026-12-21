import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TacticalActionWindow } from "@/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow";
import { TacticalActionPanel } from "@/domains/game-shell/components/TacticalActionWindow/TacticalActionPanel";
import { InvasionOverlay } from "./InvasionOverlay";
import type { InvasionView } from "./useInvasion";

const mocks = vi.hoisted(() => ({
  state: {} as Record<string, unknown>,
  view: null as unknown,
  me: { network: false } as Record<string, unknown>,
  spectator: false,
  desk: { faction: "sol", color: "red", discordId: "p1" } as
    | { faction: string; color: string; discordId: string }
    | undefined,
  players: [
    { faction: "sol", color: "red", discordId: "p1" },
    { faction: "hacan", color: "blue", discordId: "p2" },
  ],
  actions: {
    begin: vi.fn(() => Promise.resolve()),
    bombard: vi.fn(() => Promise.resolve()),
    declareCombat: vi.fn(() => Promise.resolve()),
    assignBombard: vi.fn(() => Promise.resolve()),
    commit: vi.fn(() => Promise.resolve()),
    claimCustodians: vi.fn(() => Promise.resolve()),
    returnCustodians: vi.fn(() => Promise.resolve()),
    defenseFire: vi.fn(() => Promise.resolve()),
    defensePass: vi.fn(() => Promise.resolve()),
    assignDefense: vi.fn(() => Promise.resolve()),
    next: vi.fn(() => Promise.resolve()),
    skip: vi.fn(() => Promise.resolve()),
  },
  tacticalNextStep: vi.fn(() => Promise.resolve()),
  endTactical: vi.fn(() => Promise.resolve()),
  battleStart: vi.fn(() => Promise.resolve()),
  undoMove: vi.fn(() => Promise.resolve()),
  produce: vi.fn(() => Promise.resolve()),
  fly: vi.fn(() => Promise.resolve()),
  discard: vi.fn(),
  setBattleHidden: vi.fn(),
  setNotice: vi.fn(),
  toggleActivateMode: vi.fn(),
}));

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g" }) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({
    invalidateQueries: () => Promise.resolve(),
    getQueryData: () => ({ gameState: mocks.state }),
  }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.state }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useSpaceCannon: () => ({ data: null }),
  useMoveRange: () => ({
    data: { active: null, sources: {} },
    isFetching: false,
  }),
  useBoardEditor: () => ({
    tacticalNextStep: mocks.tacticalNextStep,
    endTactical: mocks.endTactical,
    battleStart: mocks.battleStart,
    undoMove: mocks.undoMove,
    produce: mocks.produce,
  }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    planetIdToPlanetTile: {},
    tiles: {},
    playerData: mocks.players,
  }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: mocks.me }),
  useCanActAsFaction: () => () => true,
  useCanActAs: () => () => true,
}));
vi.mock("@/domains/network/useIsSpectator", () => ({
  useIsSpectator: () => mocks.spectator,
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => mocks.desk,
}));
vi.mock("@/domains/game-shell/components/KeyMoments/heroBoardFx", () => ({
  useHeroFx: (selector: (state: { stageBusy: boolean }) => unknown) =>
    selector({ stageBusy: false }),
}));
vi.mock("@/domains/movement/useFlightPlan", () => ({
  useFlightPlan: () => ({
    ships: 0,
    cargo: 0,
    systems: 0,
    blocker: null,
    fly: mocks.fly,
    discard: mocks.discard,
  }),
}));
vi.mock("@/state/appStore", () => ({
  useAppStore: (selector: (state: Record<string, unknown>) => unknown) =>
    selector({
      activateMode: false,
      toggleActivateMode: mocks.toggleActivateMode,
      setBattleHidden: mocks.setBattleHidden,
      setNotice: mocks.setNotice,
      setProductionHidden: vi.fn(),
      productionHidden: false,
      battleHidden: false,
      gravityDrive: false,
      tempesta: false,
      imperator: false,
      setSpectator: vi.fn(),
    }),
}));
vi.mock("@/api/fetchJson", () => ({
  fetchJson: vi.fn(() => Promise.resolve(mocks.view)),
}));
vi.mock("./useInvasion", async (importOriginal) => {
  // Keep the real `isSimpleTacticalInvasion` helper under test (T-0857 Attempt 3).
  const actual = await importOriginal<typeof import("./useInvasion")>();
  return {
    ...actual,
    useInvasion: () => ({ data: mocks.view }),
    useInvasionActions: () => mocks.actions,
  };
});
vi.mock("@/ds", async () => ({
  SceneHeading: (await import("@/ds/SceneHeading")).SceneHeading,
  FullscreenWindow: ({
    label,
    children,
  }: {
    label?: string;
    children?: React.ReactNode;
  }) => (
    <div role="dialog" aria-label={label}>
      {children}
    </div>
  ),
  buttonClass: () => "",
  useMoreBelow: () => [false, () => undefined],
  MoreBelowCue: () => null,
}));
vi.mock("@/hooks/useDecisionZone", () => ({ KEEPS_HAND: {} }));
vi.mock("@/domains/dice/HoldRollButton", () => ({
  HoldRollButton: ({ children }: { children?: React.ReactNode }) => (
    <button type="button">{children}</button>
  ),
}));
vi.mock("@/domains/dice/diceStage", () => ({
  soloHold: () => () => undefined,
  useDiceStage: (selector: (s: { throwDice: () => void }) => unknown) =>
    selector({ throwDice: vi.fn() }),
}));
vi.mock("@/domains/tutorial/HelpPopover", () => ({ HelpPopover: () => null }));
vi.mock("@/shared/ui/ActiveTechs/ActiveTechs", () => ({ ActiveTechs: () => null }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({
  CircularFactionIcon: () => null,
}));
vi.mock("@/shared/ui/ExtraDicePicker", () => ({
  defaultPicks: () => ({}),
  extraByGroup: () => ({}),
  ExtraDicePicker: () => null,
}));
vi.mock("./InvasionPlanetCard", () => ({
  InvasionPlanetCard: () => <article aria-label="Planet card">card</article>,
}));
vi.mock("./CustodiansClaim", () => ({ CustodiansClaim: () => null }));
vi.mock("@/entities/lookup/planets", () => ({
  getPlanetData: (id: string) => ({
    name: id === "horizon" ? "Horizon" : id === "elnath" ? "El'Nath" : id,
  }),
}));

const baseState = (over: Record<string, unknown> = {}) => ({
  activeSystem: "101",
  activeTurnPlayer: "red",
  activePlayer: "red",
  tacticalStep: "INVASION",
  tacticalMoved: false,
  activeCombat: null,
  activeInvasion: null,
  invasionResolved: false,
  invasionPossible: false,
  reactionPause: null,
  heldPlay: null,
  pendingOffers: [],
  pendingWindow: null,
  activeExploration: null,
  speaker: null,
  ...over,
});

function makeView(over: Partial<InvasionView> = {}): InvasionView {
  return {
    custodians: null,
    active: true,
    simple: false,
    source: "",
    phase: "COMMIT",
    position: "101",
    attacker: "sol",
    cargo: [],
    planets: [
      {
        planet: "horizon",
        owner: "hacan",
        shielded: false,
        hasShield: false,
        hasSpaceCannon: false,
        forces: {},
        structures: {},
        committed: {},
        contested: false,
        bombardable: false,
      },
    ],
    bombard: {
      plasmaDice: 0,
      extraDice: [],
      groups: [],
      targets: ["horizon"],
      defenders: {},
      done: true,
      pending: [],
    },
    defense: [],
    combatPlanets: [],
    optionalCombats: {},
    inCombat: false,
    results: [],
    log: [],
    combatResults: {},
    ...over,
  };
}

const combined = () => (
  <>
    <TacticalActionWindow />
    <InvasionOverlay />
  </>
);
const tacticalWindow = () =>
  screen.queryByRole("complementary", { name: "Tactical action" });
const scene = () =>
  screen.queryByRole("dialog", { name: /^Invasion of / });

beforeEach(() => {
  mocks.state = baseState();
  mocks.view = null;
  mocks.me = { network: false };
  mocks.spectator = false;
  mocks.desk = { faction: "sol", color: "red", discordId: "p1" };
  for (const fn of Object.values(mocks.actions)) {
    fn.mockReset();
    fn.mockResolvedValue(undefined);
  }
  mocks.tacticalNextStep.mockReset().mockResolvedValue(undefined);
  mocks.endTactical.mockReset().mockResolvedValue(undefined);
  mocks.battleStart.mockReset().mockResolvedValue(undefined);
  mocks.undoMove.mockReset().mockResolvedValue(undefined);
});

describe("manual Start invasion when entry into INVASION was blocked (T-0665)", () => {
  it("shows Start invasion without auto-starting; clicking begins it and opens the scene (StrictMode)", async () => {
    // Blocked entry: tacticalStep INVASION, no invasion object yet, backend says work exists.
    mocks.state = baseState({ invasionPossible: true });
    mocks.actions.begin.mockImplementation(() => {
      mocks.state = baseState({ activeInvasion: { phase: "COMMIT" } });
      mocks.view = makeView({ phase: "COMMIT" });
      return Promise.resolve();
    });
    const { rerender } = render(
      <StrictMode>
        {combined()}
      </StrictMode>,
    );

    const win = tacticalWindow();
    expect(win).not.toBeNull();
    const start = within(win!).getByRole("button", {
      name: /Start invasion/,
    });
    expect(start).toBeEnabled();
    expect(within(win!).queryByRole("button", { name: "Next step" })).toBeNull();
    expect(screen.queryByText(/Nothing to land here/)).toBeNull();
    expect(scene()).toBeNull();

    await act(async () => {
      await Promise.resolve();
    });
    expect(mocks.actions.begin).not.toHaveBeenCalled();

    fireEvent.click(start);
    await waitFor(() => expect(mocks.actions.begin).toHaveBeenCalledTimes(1));
    await act(async () => {
      await Promise.resolve();
    });
    expect(mocks.actions.begin).toHaveBeenCalledTimes(1);
    rerender(
      <StrictMode>
        {combined()}
      </StrictMode>,
    );

    expect(tacticalWindow()).toBeNull();
    expect(scene()).not.toBeNull();
    expect(
      within(scene()!).getByRole("article", { name: "Planet card" }),
    ).toBeInTheDocument();
  });

  it("keeps Start disabled while a reaction pause holds the entry, then enables it once the pause clears", async () => {
    mocks.state = baseState({
      invasionPossible: true,
      reactionPause: { label: "Start of the invasion" },
    });
    mocks.actions.begin.mockImplementation(() => {
      mocks.state = baseState({ activeInvasion: { phase: "COMMIT" } });
      mocks.view = makeView({ phase: "COMMIT" });
      return Promise.resolve();
    });
    const { rerender } = render(
      <StrictMode>
        {combined()}
      </StrictMode>,
    );
    const win = tacticalWindow();
    expect(win).not.toBeNull();
    const start = within(win!).getByRole("button", { name: /Start invasion/ });
    expect(start).toBeDisabled();
    expect(screen.queryByText(/Nothing to land here/)).toBeNull();

    mocks.state = baseState({ invasionPossible: true, reactionPause: null });
    rerender(
      <StrictMode>
        {combined()}
      </StrictMode>,
    );
    const enabled = within(tacticalWindow()!).getByRole("button", {
      name: /Start invasion/,
    });
    expect(enabled).toBeEnabled();
    fireEvent.click(enabled);
    await waitFor(() => expect(mocks.actions.begin).toHaveBeenCalledTimes(1));
    await act(async () => {
      await Promise.resolve();
    });
    expect(mocks.actions.begin).toHaveBeenCalledTimes(1);
  });

  it("the empty and resolved no-invasion-possible states keep Next and the resolved-style note", () => {
    mocks.state = baseState({
      activeInvasion: null,
      invasionResolved: false,
      invasionPossible: false,
    });
    const { rerender } = render(combined());
    let win = tacticalWindow();
    expect(win).not.toBeNull();
    expect(
      within(win!).queryByRole("button", { name: /Start invasion/ }),
    ).toBeNull();
    expect(
      within(win!).getByRole("button", { name: "Next step" }),
    ).toBeInTheDocument();
    expect(
      within(win!).getByText(/Invasion resolved for this action/),
    ).toBeInTheDocument();
    expect(scene()).toBeNull();

    mocks.state = baseState({
      activeInvasion: null,
      invasionResolved: true,
      invasionPossible: false,
    });
    rerender(combined());
    win = tacticalWindow();
    expect(win).not.toBeNull();
    expect(
      within(win!).queryByRole("button", { name: /Start invasion/ }),
    ).toBeNull();
    expect(
      within(win!).getByRole("button", { name: "Next step" }),
    ).toBeInTheDocument();
    expect(
      within(win!).getByText(/Invasion resolved for this action/),
    ).toBeInTheDocument();
  });

  it("gates Start invasion to the active player on the second panel mount (network)", () => {
    mocks.state = baseState({ invasionPossible: true });
    const props = {
      activeSystem: "101",
      tacticalStep: "INVASION",
      systemLabel: "101",
      activePlayerColor: "red",
    } as const;

    // Defender seat.
    mocks.me = { network: true, player_id: "p2" };
    mocks.desk = { faction: "hacan", color: "blue", discordId: "p2" };
    const { rerender } = render(<TacticalActionPanel {...props} />);
    expect(
      screen.queryByRole("button", { name: /Start invasion/ }),
    ).toBeNull();

    // Spectator seat.
    mocks.spectator = true;
    mocks.desk = undefined;
    rerender(<TacticalActionPanel {...props} />);
    expect(
      screen.queryByRole("button", { name: /Start invasion/ }),
    ).toBeNull();

    // Active player seat sees the control.
    mocks.spectator = false;
    mocks.me = { network: true, player_id: "p1" };
    mocks.desk = { faction: "sol", color: "red", discordId: "p1" };
    rerender(<TacticalActionPanel {...props} />);
    expect(
      screen.getByRole("button", { name: /Start invasion/ }),
    ).toBeEnabled();
  });
});
