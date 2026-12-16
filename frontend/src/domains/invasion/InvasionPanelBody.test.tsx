import { StrictMode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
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
    mapPick: {
      targets: [] as string[],
      enabled: false,
      onPick: null as ((planet: string) => void) | null,
    },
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
  };
});

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g" }) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({ invalidateQueries: () => Promise.resolve() }),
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
vi.mock("@/api/fetchJson", () => ({ fetchJson: mocks.fetchJson }));
vi.mock("./useInvasion", () => ({
  useInvasion: () => ({ data: mocks.view }),
  useInvasionActions: () => mocks.actions,
}));
vi.mock("@/domains/strategy/mapPick", () => ({
  useMapPick: (
    _kind: string,
    targets: string[],
    onPick: (planet: string) => void,
    options?: { enabled?: boolean },
  ) => {
    mocks.mapPick.targets = targets;
    mocks.mapPick.enabled = options?.enabled === true;
    mocks.mapPick.onPick = onPick;
    return { active: true, registered: true, claim: () => {} };
  },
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
  mocks.mapPick.targets = [];
  mocks.mapPick.enabled = false;
  mocks.mapPick.onPick = null;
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
});

describe("InvasionPanelBody", () => {
  it("picks a planet from the map pick, stages one unit and lands with one confirm", async () => {
    mocks.actions.next.mockResolvedValue(undefined);
    render(
      <StrictMode>
        <InvasionPanelBody />
      </StrictMode>,
    );

    expect(mocks.mapPick.enabled).toBe(true);
    expect(mocks.mapPick.targets).toEqual(["horizon", "elnath"]);
    act(() => mocks.mapPick.onPick!("horizon"));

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
});
