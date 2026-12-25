import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { playerRgb } from "@/domains/strategy/PlayerChip";
import { InvasionPanelBody } from "./InvasionPanelBody";
import type {
  InvasionPlanet,
  InvasionUnit,
  InvasionView,
} from "./useInvasion";

const mocks = vi.hoisted(() => {
  const never = () => new Promise<void>(() => {});
  return {
    state: {} as Record<string, unknown>,
    view: null as unknown,
    afterView: null as unknown,
    nextImpl: never as () => Promise<void>,
    actions: {
      begin: vi.fn(async () => {}),
      bombard: vi.fn(async () => {}),
      declareCombat: vi.fn(async () => {}),
      assignBombard: vi.fn(async () => {}),
      commit: vi.fn(async () => {}),
      claimCustodians: vi.fn(async () => {}),
      returnCustodians: vi.fn(async () => {}),
      defenseFire: vi.fn(async () => {}),
      defensePass: vi.fn(async () => {}),
      assignDefense: vi.fn(async () => {}),
      next: vi.fn(() => mocks.nextImpl()),
      skip: vi.fn(async () => {}),
    },
    battleStart: vi.fn(async () => {}),
    setBattleHidden: vi.fn(),
    setNotice: vi.fn(),
    fetchJson: vi.fn(() => Promise.resolve(mocks.afterView)),
    throwDice: vi.fn(),
    mapPick: null as {
      kind: string;
      targets: string[];
      onPick: (target: string) => void;
      enabled?: boolean;
      hue?: string;
    } | null,
  };
});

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
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    planetIdToPlanetTile: {},
    tiles: {},
    playerData: [
      { faction: "sol", color: "red", discordId: "p1" },
      { faction: "hacan", color: "blue", discordId: "p2" },
    ],
  }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: { network: false } }),
  useCanActAsFaction: () => () => true,
}));
vi.mock("@/domains/network/useIsSpectator", () => ({
  useIsSpectator: () => false,
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => ({ faction: "sol", color: "red" }),
}));
vi.mock("@/state/appStore", () => ({
  useAppStore: (selector: (state: Record<string, unknown>) => unknown) =>
    selector({
      setBattleHidden: mocks.setBattleHidden,
      setNotice: mocks.setNotice,
    }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ battleStart: mocks.battleStart }),
}));
// Capture the registered map pick instead of the real registry: invoking ``onPick`` below
// is exactly what a click on a glowing planet on the map does.
vi.mock("@/domains/strategy/mapPick", () => ({
  useMapPick: (
    kind: string,
    targets: string[],
    onPick: (target: string) => void,
    options?: { enabled?: boolean; hue?: string },
  ) => {
    mocks.mapPick = { kind, targets, onPick, enabled: options?.enabled, hue: options?.hue };
    return { active: true, registered: targets.length > 0, claim: vi.fn() };
  },
  useMapTargets: () => ({ active: true, registered: false, claim: vi.fn() }),
}));
vi.mock("@/api/fetchJson", () => ({ fetchJson: mocks.fetchJson }));
vi.mock("./useInvasion", () => ({
  useInvasion: () => ({ data: mocks.view }),
  useInvasionActions: () => mocks.actions,
}));
vi.mock("@/domains/dice/HoldRollButton", () => ({
  HoldRollButton: ({
    children,
    disabled,
    onFire,
  }: {
    children?: React.ReactNode;
    disabled?: boolean;
    onFire?: () => void;
  }) => (
    <button type="button" disabled={disabled} onClick={onFire}>
      {children}
    </button>
  ),
}));
vi.mock("@/domains/dice/diceStage", () => ({
  soloHold: () => () => undefined,
  useDiceStage: (selector: (s: { throwDice: () => void }) => unknown) =>
    selector({ throwDice: mocks.throwDice }),
}));
vi.mock("@/entities/lookup/planets", () => ({
  getPlanetData: (id: string) => ({
    name: id === "horizon" ? "Horizon" : id === "elnath" ? "El'Nath" : id,
  }),
}));
vi.mock("@/shared/ui/ActiveTechs/ActiveTechs", () => ({ ActiveTechs: () => null }));
vi.mock("@/shared/ui/Unit", () => ({ Unit: () => null }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({
  CircularFactionIcon: () => null,
}));
vi.mock("@/shared/ui/ExtraDicePicker", () => ({
  defaultPicks: () => ({}),
  extraByGroup: () => ({}),
  ExtraDicePicker: () => null,
}));

const unit = (
  baseType: string,
  asyncId: string,
  name: string,
  count: number,
): InvasionUnit => ({
  baseType,
  asyncId,
  name,
  count,
  damaged: 0,
  sustain: false,
  baseHitsOn: 8,
});

const planet = (
  id: string,
  extra: Partial<InvasionPlanet> = {},
): InvasionPlanet => ({
  planet: id,
  owner: "hacan",
  shielded: false,
  hasShield: false,
  hasSpaceCannon: false,
  forces: {},
  structures: {},
  committed: {},
  contested: false,
  bombardable: false,
  ...extra,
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
    cargo: [unit("infantry", "gf", "Spec Ops", 4)],
    planets: [planet("horizon"), planet("elnath")],
    bombard: {
      plasmaDice: 0,
      extraDice: [],
      groups: [],
      targets: [],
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

const baseState = (over: Record<string, unknown> = {}) => ({
  activeInvasion: { phase: "COMMIT" },
  invasionResolved: false,
  reactionPause: null,
  heldPlay: null,
  pendingWindow: null,
  pendingOffers: [],
  activeCombat: null,
  activeExploration: null,
  activeTurnPlayer: "red",
  activePlayer: "red",
  ...over,
});

beforeEach(() => {
  mocks.state = baseState();
  mocks.view = makeView();
  mocks.afterView = makeView({
    results: [
      {
        planet: "horizon",
        previousOwner: "hacan",
        outcome: "captured",
        destroyedStructures: {},
        explore: false,
      },
    ],
  });
  mocks.nextImpl = () => new Promise<void>(() => {});
  for (const fn of Object.values(mocks.actions)) {
    fn.mockReset();
    fn.mockResolvedValue(undefined);
  }
  mocks.actions.next.mockImplementation(() => mocks.nextImpl());
  mocks.battleStart.mockReset().mockResolvedValue(undefined);
  mocks.setBattleHidden.mockReset();
  mocks.setNotice.mockReset();
  mocks.fetchJson.mockReset();
  mocks.fetchJson.mockImplementation(() => Promise.resolve(mocks.afterView));
  mocks.throwDice.mockReset();
  mocks.mapPick = null;
});

describe("InvasionPanelBody", () => {
  it("picks a planet card inside the scene, stages one unit and lands with one confirm", async () => {
    mocks.actions.next.mockResolvedValue(undefined);
    render(
      <StrictMode>
        <InvasionPanelBody />
      </StrictMode>,
    );

    const horizon = screen.getByRole("article", { name: "Planet Horizon" });
    fireEvent.click(horizon);

    const land = screen.getByRole("button", { name: /^Land 1 unit$/ });
    expect(land).toBeEnabled();
    fireEvent.click(land);

    await waitFor(() =>
      expect(mocks.actions.commit).toHaveBeenCalledWith([
        { planet: "horizon", baseType: "infantry", count: 1 },
      ]),
    );
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));
    expect(mocks.fetchJson).toHaveBeenCalledWith(
      "/bot/tactical/invasion",
      "invasion",
    );
    expect(mocks.setNotice).toHaveBeenCalledWith(
      "Horizon: captured",
      "info",
    );
    // One click: no second "Continue to Space Cannon Defense" control appears.
    expect(screen.queryByRole("button", { name: /Continue to/ })).toBeNull();
  });

  it("stages cargo with unit chips and All here, then lands everything at once", async () => {
    mocks.actions.next.mockResolvedValue(undefined);
    mocks.view = makeView({
      cargo: [unit("infantry", "gf", "Spec Ops", 2), unit("mech", "mf", "Mech", 1)],
      planets: [planet("horizon")],
    });
    render(<InvasionPanelBody />);

    const controls = screen.getByRole("group", { name: "Landing controls" });
    const chips = within(controls).getByRole("group", { name: "Unit to land" });
    const specOps = within(chips).getByRole("button", { name: /Spec Ops \(2 left\)/ });
    const mech = within(chips).getByRole("button", { name: /Mech \(1 left\)/ });
    expect(specOps).toHaveAttribute("aria-pressed", "true");
    expect(mech).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(mech);
    expect(mech).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(screen.getByRole("button", { name: "All here" }));
    const land = within(controls).getByRole("button", { name: /^Land 3 units$/ });
    expect(controls).not.toContainElement(screen.getByRole("button", { name: "Clear" }));
    fireEvent.click(land);

    await waitFor(() =>
      expect(mocks.actions.commit).toHaveBeenCalledWith(
        expect.arrayContaining([
          { planet: "horizon", baseType: "infantry", count: 2 },
          { planet: "horizon", baseType: "mech", count: 1 },
        ]),
      ),
    );
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));
  });

  it("clears the stage when a commit opens a choice and advances once the choice resolves", async () => {
    mocks.view = makeView({ cargo: [unit("infantry", "gf", "Spec Ops", 1)] });
    mocks.actions.commit.mockImplementation(() => {
      mocks.state = baseState({
        pendingOffers: [
          { id: "offer-1", playerId: "p2", mandatory: true, label: "Viper EX-23" },
        ],
      });
      return Promise.resolve();
    });
    // The engine rejects `next` while the commit choice holds the invasion.
    mocks.nextImpl = () =>
      (mocks.state.pendingOffers as unknown[]).length > 0
        ? Promise.reject(new Error("Viper EX-23: waiting for that choice first."))
        : Promise.resolve();
    const { rerender } = render(
      <StrictMode>
        <InvasionPanelBody />
      </StrictMode>,
    );

    fireEvent.click(screen.getByRole("article", { name: "Planet Horizon" }));
    fireEvent.click(screen.getByRole("button", { name: /^Land 1 unit$/ }));

    await waitFor(() =>
      expect(mocks.actions.commit).toHaveBeenCalledWith([
        { planet: "horizon", baseType: "infantry", count: 1 },
      ]),
    );
    // Stage is cleared right after the commit, even though the follow-up `next` is held.
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /^Land nothing$/ })).toBeEnabled(),
    );
    expect(mocks.actions.next).not.toHaveBeenCalled();

    // The choice is answered: the invasion advances on its own, without a second commit.
    mocks.state = baseState({ activeInvasion: { phase: "COMMIT" } });
    mocks.view = makeView({ cargo: [] });
    rerender(
      <StrictMode>
        <InvasionPanelBody />
      </StrictMode>,
    );
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));
    expect(mocks.actions.commit).toHaveBeenCalledTimes(1);
    expect(mocks.setNotice).toHaveBeenCalledWith("Horizon: captured", "info");
  });

  it("lands more units after the choice resolves while cargo is left", async () => {
    mocks.view = makeView({
      cargo: [unit("infantry", "gf", "Spec Ops", 2)],
      planets: [planet("horizon"), planet("elnath")],
    });
    let commitCalls = 0;
    mocks.actions.commit.mockImplementation(() => {
      commitCalls += 1;
      if (commitCalls === 1) {
        mocks.state = baseState({
          pendingOffers: [
            { id: "offer-1", playerId: "p2", mandatory: true, label: "Viper EX-23" },
          ],
        });
      }
      return Promise.resolve();
    });
    mocks.nextImpl = () => Promise.resolve();
    const { rerender } = render(
      <StrictMode>
        <InvasionPanelBody />
      </StrictMode>,
    );

    fireEvent.click(screen.getByRole("article", { name: "Planet Horizon" }));
    fireEvent.click(screen.getByRole("button", { name: /^Land 1 unit$/ }));
    await waitFor(() =>
      expect(mocks.actions.commit).toHaveBeenCalledWith([
        { planet: "horizon", baseType: "infantry", count: 1 },
      ]),
    );
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /^Land nothing$/ })).toBeEnabled(),
    );
    expect(mocks.actions.next).not.toHaveBeenCalled();

    // The choice is answered; cargo is left, so the panel stays at COMMIT for more landings.
    mocks.state = baseState({ activeInvasion: { phase: "COMMIT" } });
    mocks.view = makeView({
      cargo: [unit("infantry", "gf", "Spec Ops", 1)],
      planets: [planet("horizon"), planet("elnath")],
    });
    rerender(
      <StrictMode>
        <InvasionPanelBody />
      </StrictMode>,
    );
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /^Land nothing$/ })).toBeEnabled(),
    );
    expect(mocks.actions.next).not.toHaveBeenCalled();
    expect(
      screen.getByRole("button", { name: /Spec Ops \(1 left\)/ }),
    ).toBeEnabled();

    fireEvent.click(screen.getByRole("article", { name: "Planet El'Nath" }));
    fireEvent.click(screen.getByRole("button", { name: /^Land 1 unit$/ }));
    await waitFor(() =>
      expect(mocks.actions.commit).toHaveBeenLastCalledWith([
        { planet: "elnath", baseType: "infantry", count: 1 },
      ]),
    );
    expect(mocks.actions.commit).toHaveBeenCalledTimes(2);
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));
  });

  it("keeps the stage when the commit itself is rejected and does not advance", async () => {
    mocks.actions.commit.mockRejectedValueOnce(
      new Error("Only 0 infantry in the space area."),
    );
    render(
      <StrictMode>
        <InvasionPanelBody />
      </StrictMode>,
    );

    fireEvent.click(screen.getByRole("article", { name: "Planet Horizon" }));
    fireEvent.click(screen.getByRole("button", { name: /^Land 1 unit$/ }));
    await waitFor(() =>
      expect(mocks.actions.commit).toHaveBeenCalledWith([
        { planet: "horizon", baseType: "infantry", count: 1 },
      ]),
    );
    await act(async () => {
      await Promise.resolve();
    });
    expect(screen.getByRole("button", { name: /^Land 1 unit$/ })).toBeEnabled();
    expect(mocks.actions.next).not.toHaveBeenCalled();
  });

  it("holds the landing advance while a reaction pause is open after the commit", async () => {
    mocks.view = makeView({ cargo: [unit("infantry", "gf", "Spec Ops", 1)] });
    mocks.actions.commit.mockImplementation(() => {
      mocks.state = baseState({
        reactionPause: { label: "After units are committed" },
      });
      return Promise.resolve();
    });
    mocks.nextImpl = () =>
      mocks.state.reactionPause != null
        ? Promise.reject(new Error("Reaction window is open."))
        : Promise.resolve();
    const { rerender } = render(
      <StrictMode>
        <InvasionPanelBody />
      </StrictMode>,
    );

    fireEvent.click(screen.getByRole("article", { name: "Planet Horizon" }));
    fireEvent.click(screen.getByRole("button", { name: /^Land 1 unit$/ }));
    await waitFor(() =>
      expect(mocks.actions.commit).toHaveBeenCalledWith([
        { planet: "horizon", baseType: "infantry", count: 1 },
      ]),
    );
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /^Land nothing$/ })).toBeEnabled(),
    );
    expect(mocks.actions.next).not.toHaveBeenCalled();

    mocks.state = baseState({ activeInvasion: { phase: "COMMIT" } });
    mocks.view = makeView({
      cargo: [],
      planets: [planet("horizon", { committed: { infantry: 1 } })],
    });
    rerender(
      <StrictMode>
        <InvasionPanelBody />
      </StrictMode>,
    );
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));
    expect(mocks.actions.commit).toHaveBeenCalledTimes(1);
  });

  it("recovers a deferred commit advance on a fresh mount after a reload (StrictMode)", async () => {
    mocks.state = baseState({
      activeInvasion: { phase: "COMMIT" },
      pendingOffers: [
        { id: "offer-1", playerId: "p1", mandatory: true, label: "Viper EX-23" },
      ],
    });
    mocks.view = makeView({
      cargo: [],
      planets: [planet("horizon", { committed: { infantry: 1 } })],
      custodians: {
        onBoard: false,
        claimed: true,
        canReturn: false,
        canClaim: false,
        reason: null,
        cost: 6,
        influence: {},
        tradeGoods: 0,
        blockedPlanets: ["horizon"],
      },
    });
    const { rerender } = render(
      <StrictMode>
        <InvasionPanelBody />
      </StrictMode>,
    );
    // Fresh mount with the pending choice already present: nothing advances yet.
    await act(async () => {
      await Promise.resolve();
    });
    expect(mocks.actions.next).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: /^Land nothing$/ })).toBeDisabled();

    // The choice resolves: the owed advance fires exactly once, without a remount.
    mocks.state = baseState({ activeInvasion: { phase: "COMMIT" } });
    rerender(
      <StrictMode>
        <InvasionPanelBody />
      </StrictMode>,
    );
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 10));
    });
    expect(mocks.actions.next).toHaveBeenCalledTimes(1);
  });

  it("renders no advance button in a settled phase and advances by itself once (StrictMode)", async () => {
    mocks.state = baseState({
      activeInvasion: { phase: "SPACE_CANNON_DEFENSE" },
    });
    mocks.view = makeView({
      phase: "SPACE_CANNON_DEFENSE",
      cargo: [],
      defense: [
        {
          planet: "horizon",
          shooters: [],
          extraDice: [],
          status: "resolved",
          hits: 0,
          required: 0,
        },
      ],
    });
    render(
      <StrictMode>
        <InvasionPanelBody />
      </StrictMode>,
    );

    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));
    expect(
      screen.queryByRole("button", { name: /Continue to|Land|Skip bombardment/ }),
    ).toBeNull();
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 10));
    });
    expect(mocks.actions.next).toHaveBeenCalledTimes(1);
  });

  it("waits for a reaction pause before advancing a settled phase", async () => {
    mocks.state = baseState({
      activeInvasion: { phase: "SPACE_CANNON_DEFENSE" },
      reactionPause: { label: "Start of the invasion" },
    });
    mocks.view = makeView({ phase: "SPACE_CANNON_DEFENSE", cargo: [] });
    const { rerender } = render(<InvasionPanelBody />);
    await act(async () => {
      await Promise.resolve();
    });
    expect(mocks.actions.next).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: /Continue to/ })).toBeNull();

    mocks.state = baseState({
      activeInvasion: { phase: "SPACE_CANNON_DEFENSE" },
      reactionPause: null,
    });
    rerender(<InvasionPanelBody />);
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));
  });

  it("shows Roll bombardment only when a unit can bombard", () => {
    mocks.state = baseState({ activeInvasion: { phase: "BOMBARDMENT" } });
    mocks.view = makeView({
      phase: "BOMBARDMENT",
      cargo: [],
      bombard: {
        plasmaDice: 0,
        extraDice: [],
        groups: [
          {
            baseType: "dreadnought",
            asyncId: "dn",
            name: "Dreadnought",
            count: 1,
            hitsOn: 5,
            dicePerUnit: 1,
            expectedHits: 0.5,
          },
        ],
        targets: ["horizon"],
        defenders: {},
        done: false,
        pending: [],
      },
      planets: [planet("horizon", { bombardable: true })],
    });
    const { rerender } = render(<InvasionPanelBody />);
    expect(
      screen.getByRole("button", { name: /Roll bombardment/ }),
    ).toBeInTheDocument();

    mocks.view = makeView({
      phase: "BOMBARDMENT",
      cargo: [],
      bombard: {
        plasmaDice: 0,
        extraDice: [],
        groups: [],
        targets: [],
        defenders: {},
        done: true,
        pending: [],
      },
      planets: [planet("horizon")],
    });
    rerender(<InvasionPanelBody />);
    expect(screen.queryByRole("button", { name: /Roll bombardment/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Skip bombardment/ })).toBeNull();
  });

  it("keeps one explicit Finish invasion confirm and waits for exploration", async () => {
    mocks.actions.next.mockResolvedValue(undefined);
    mocks.state = baseState({ activeInvasion: { phase: "ESTABLISH" } });
    mocks.view = makeView({
      phase: "ESTABLISH",
      cargo: [],
      planets: [planet("horizon", { owner: "sol" })],
      results: [
        {
          planet: "horizon",
          previousOwner: "hacan",
          outcome: "captured",
          destroyedStructures: {},
          explore: false,
        },
      ],
    });
    const { rerender } = render(<InvasionPanelBody />);
    await act(async () => {
      await Promise.resolve();
    });
    expect(mocks.actions.next).not.toHaveBeenCalled();
    const finish = screen.getByRole("button", { name: /Finish invasion/ });
    fireEvent.click(finish);
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));

    mocks.state = baseState({
      activeInvasion: { phase: "ESTABLISH" },
      activeExploration: { id: "explore-1" },
    });
    mocks.actions.next.mockClear();
    rerender(<InvasionPanelBody />);
    expect(screen.getByRole("button", { name: /Finish invasion/ })).toBeDisabled();
    expect(
      screen.getByText(/Resolve the exploration cards to continue/),
    ).toBeInTheDocument();
  });

  it("auto-finishes a simple ESTABLISH once exploration resolves, with no Finish invasion click", async () => {
    mocks.actions.next.mockResolvedValue(undefined);
    mocks.state = baseState({
      activeInvasion: { phase: "ESTABLISH" },
      activeExploration: { id: "explore-1" },
    });
    mocks.view = makeView({
      phase: "ESTABLISH",
      simple: true,
      cargo: [],
      planets: [planet("horizon", { owner: "sol" })],
      results: [
        {
          planet: "horizon",
          previousOwner: "hacan",
          outcome: "captured",
          destroyedStructures: {},
          explore: true,
        },
      ],
    });
    const { rerender } = render(<InvasionPanelBody />);
    await act(async () => {
      await Promise.resolve();
    });
    // Exploration is a real decision window: it holds the auto-finish, and there
    // is no manual Finish invasion button for a simple invasion.
    expect(mocks.actions.next).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: /Finish invasion/ })).toBeNull();
    expect(
      screen.getByText(/Resolve the exploration cards to continue/),
    ).toBeInTheDocument();

    // Exploration resolved: the invasion finishes by itself and the tactical
    // step can go straight on to production.
    mocks.state = baseState({ activeInvasion: { phase: "ESTABLISH" } });
    rerender(<InvasionPanelBody />);
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));

    // The server's answer closes the invasion: its step ends and the action goes
    // on to production - still without any Finish invasion click or button.
    mocks.state = baseState({ activeInvasion: null, invasionResolved: true });
    rerender(<InvasionPanelBody />);
    expect(screen.queryByRole("button", { name: /Finish invasion/ })).toBeNull();
    expect(
      screen.getByText(/Invasion resolved for this action/),
    ).toBeInTheDocument();
  });

  it("does not announce 'No landing.' when the auto-finished simple invasion is already closed", async () => {
    mocks.actions.next.mockResolvedValue(undefined);
    // After the ESTABLISH `next` the server reports the invasion closed with no results.
    mocks.afterView = { ...makeView({ results: [] }), active: false };
    mocks.state = baseState({ activeInvasion: { phase: "ESTABLISH" } });
    mocks.view = makeView({
      phase: "ESTABLISH",
      simple: true,
      cargo: [],
      planets: [planet("horizon", { owner: "sol" })],
      results: [
        {
          planet: "horizon",
          previousOwner: "hacan",
          outcome: "captured",
          destroyedStructures: {},
          explore: false,
        },
      ],
    });
    render(<InvasionPanelBody />);

    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(mocks.fetchJson).toHaveBeenCalled());
    await act(async () => {
      await Promise.resolve();
    });
    // The closed view must not overwrite the landing outcome with a false "No landing.".
    expect(mocks.setNotice).not.toHaveBeenCalledWith("No landing.", "info");
    expect(mocks.setNotice).not.toHaveBeenCalled();
  });

  it("shows the Finish invasion fallback when the simple auto-finish rejects, and retries on click", async () => {
    mocks.actions.next.mockRejectedValueOnce(new Error("422"));
    mocks.actions.next.mockResolvedValue(undefined);
    mocks.state = baseState({ activeInvasion: { phase: "ESTABLISH" } });
    mocks.view = makeView({
      phase: "ESTABLISH",
      simple: true,
      cargo: [],
      planets: [planet("horizon", { owner: "sol" })],
    });
    render(<InvasionPanelBody />);

    // The auto advance fired once and failed: the manual fallback appears (one confirm).
    const finish = await screen.findByRole("button", { name: /Finish invasion/ });
    expect(mocks.actions.next).toHaveBeenCalledTimes(1);
    fireEvent.click(finish);
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(2));
  });

  it("opens the ground battle from the panel and shows the combat note while it runs", async () => {
    mocks.state = baseState({ activeInvasion: { phase: "GROUND_COMBAT" } });
    mocks.view = makeView({
      phase: "GROUND_COMBAT",
      cargo: [],
      planets: [planet("elnath", { contested: true })],
      combatPlanets: ["elnath"],
    });
    const { rerender } = render(<InvasionPanelBody />);
    const fight = screen.getByRole("button", { name: /Fight for/ });
    fireEvent.click(fight);
    await waitFor(() => expect(mocks.battleStart).toHaveBeenCalledWith("elnath"));
    expect(mocks.setBattleHidden).toHaveBeenCalledWith(false);

    mocks.view = makeView({
      phase: "GROUND_COMBAT",
      cargo: [],
      planets: [planet("elnath", { contested: true })],
      combatPlanets: ["elnath"],
      inCombat: true,
    });
    rerender(<InvasionPanelBody />);
    expect(
      screen.getByText(/Ground combat in progress\. Resolve it in the battle window/),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Fight for/ })).toBeNull();
  });

  it("simple invasion: map clicks stage +1 each, remove-one unstages, one Land commit, no planet cards", async () => {
    mocks.actions.next.mockResolvedValue(undefined);
    mocks.view = makeView({ simple: true });
    render(<InvasionPanelBody />);

    // The single cargo type is auto-armed and the glowing planets are the pick targets.
    expect(
      screen.getByRole("button", { name: /Spec Ops \(4 left\)/ }),
    ).toHaveAttribute("aria-pressed", "true");
    expect(mocks.mapPick?.kind).toBe("planet");
    expect(mocks.mapPick?.targets).toEqual(["horizon", "elnath"]);
    expect(mocks.mapPick?.enabled).toBe(true);
    // A whole CSS colour: bare components ("1 2 3") draw no ring on the planet.
    expect(mocks.mapPick?.hue).toBe(playerRgb("red"));
    expect(mocks.mapPick?.hue).not.toBe(playerRgb(null));
    // No planet cards in the simple case.
    expect(screen.queryByRole("article", { name: "Planet Horizon" })).toBeNull();
    // Exactly one hint (the brief): no duplicate in the landing controls (T-0862 attempt 2).
    expect(
      screen.getAllByText(/Click a glowing planet on the map/),
    ).toHaveLength(1);

    // Two map clicks stage two units on Horizon: the planet line carries the count on its
    // remove-one button (T-0877 quick landing: units buttons, one line per planet, no summary text).
    act(() => mocks.mapPick?.onPick("horizon"));
    act(() => mocks.mapPick?.onPick("horizon"));
    expect(screen.getByRole("button", { name: /^Land 2 units$/ })).toBeEnabled();
    const stagedLine = screen.getByRole("button", { name: "Remove one Spec Ops from Horizon" });
    expect(stagedLine).toHaveTextContent("2");
    expect(stagedLine.closest("li")).toHaveTextContent(/Horizon/);

    // Remove-one unstages one unit.
    fireEvent.click(stagedLine);
    expect(screen.getByRole("button", { name: /^Land 1 unit$/ })).toBeEnabled();
    expect(
      screen.getByRole("button", { name: "Remove one Spec Ops from Horizon" }),
    ).toHaveTextContent("1");

    fireEvent.click(screen.getByRole("button", { name: /^Land 1 unit$/ }));
    await waitFor(() =>
      expect(mocks.actions.commit).toHaveBeenCalledWith([
        { planet: "horizon", baseType: "infantry", count: 1 },
      ]),
    );
    expect(mocks.actions.commit).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));
  });

  it("simple invasion: a Custodians-blocked planet is no pick target and stages nothing", () => {
    mocks.view = makeView({
      simple: true,
      custodians: {
        onBoard: false,
        claimed: true,
        canReturn: false,
        canClaim: false,
        reason: null,
        cost: 6,
        influence: {},
        tradeGoods: 0,
        blockedPlanets: ["elnath"],
      },
    });
    render(<InvasionPanelBody />);

    expect(mocks.mapPick?.targets).toEqual(["horizon"]);

    // Even if a click on the blocked planet somehow arrives, nothing is staged
    // (with Custodians claimed, "Land nothing" stays disabled until something stages).
    act(() => mocks.mapPick?.onPick("elnath"));
    expect(screen.getByRole("button", { name: /^Land nothing$/ })).toBeDisabled();
    expect(screen.queryByRole("button", { name: /^Land 1 unit$/ })).toBeNull();

    act(() => mocks.mapPick?.onPick("horizon"));
    expect(screen.getByRole("button", { name: /^Land 1 unit$/ })).toBeEnabled();
  });

  it("draws no landing strip once the landing is committed and the advance is owed (T-0929)", async () => {
    mocks.state = baseState({ activeInvasion: { phase: "COMMIT" } });
    mocks.view = makeView({
      simple: true,
      cargo: [],
      planets: [
        planet("horizon", { committed: { infantry: 1 } }),
        planet("elnath", { committed: { infantry: 1 } }),
      ],
    });
    const { container } = render(<InvasionPanelBody />);
    expect(container).toBeEmptyDOMElement();
    expect(screen.queryByRole("button", { name: /^Land nothing$/ })).toBeNull();
    expect(screen.queryByText(/No ground forces left in orbit/)).toBeNull();
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));
  });

  it("non-simple invasion keeps the planet cards in the scene and registers no map pick", () => {
    render(<InvasionPanelBody />);
    expect(
      screen.getByRole("article", { name: "Planet Horizon" }),
    ).toBeInTheDocument();
    // The map pick mounts only for a simple landing: nothing registered here.
    expect(mocks.mapPick).toBeNull();
  });
});
