import { StrictMode } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { InvasionOverlay } from "./InvasionOverlay";
import type { InvasionView } from "./useInvasion";

const mocks = vi.hoisted(() => ({
  state: {} as Record<string, unknown>,
  view: null as unknown,
  invalidate: vi.fn(() => Promise.resolve()),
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
    next: vi.fn(async () => {}),
    skip: vi.fn(async () => {}),
  },
}));

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g" }) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({
    invalidateQueries: mocks.invalidate,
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
  useDeskPlayer: () => ({ faction: "sol", color: "red", discordId: "p1" }),
}));
vi.mock("@/domains/game-shell/components/KeyMoments/heroBoardFx", () => ({
  useHeroFx: (selector: (state: { stageBusy: boolean }) => unknown) =>
    selector({ stageBusy: false }),
}));
vi.mock("@/state/appStore", () => ({
  useAppStore: (selector: (state: Record<string, unknown>) => unknown) =>
    selector({ setBattleHidden: vi.fn(), setNotice: vi.fn() }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ battleStart: vi.fn(async () => {}) }),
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

function makeView(over: Partial<InvasionView> = {}): InvasionView {
  return {
    custodians: null,
    active: true,
    simple: false,
    source: "",
    phase: "SPACE_CANNON_DEFENSE",
    position: "101",
    attacker: "sol",
    cargo: [],
    planets: [
      {
        planet: "horizon",
        owner: "hacan",
        shielded: false,
        hasShield: false,
        hasSpaceCannon: true,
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

it("the heading names the sub-step, the system and its planets", () => {
  render(<InvasionOverlay />);
  expect(screen.getByText(/^Space cannon defense · 101/)).toBeInTheDocument();
});

beforeEach(() => {
  mocks.state = {
    tacticalStep: null,
    activeInvasion: { phase: "SPACE_CANNON_DEFENSE" },
    speaker: null,
  };
  mocks.view = makeView({
    source: "leaders:yinhero",
    phase: "SPACE_CANNON_DEFENSE",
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
  mocks.invalidate.mockReset().mockResolvedValue(undefined);
  for (const fn of Object.values(mocks.actions)) {
    fn.mockReset().mockResolvedValue(undefined);
  }
});

describe("InvasionOverlay (one fullscreen scene for tactical and component invasions)", () => {
  it("shows the component invasion window when the tactical step is not INVASION", () => {
    render(<InvasionOverlay />);
    expect(
      screen.getByRole("dialog", { name: /^Invasion of / }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("article", { name: "Planet card" }),
    ).toBeInTheDocument();
  });

  it("opens the fullscreen scene for a tactical-action invasion too", () => {
    mocks.state = {
      tacticalStep: "INVASION",
      activeInvasion: { phase: "COMMIT" },
      speaker: null,
    };
    mocks.view = makeView({ phase: "COMMIT", planets: [makeView().planets[0]] });
    render(
      <StrictMode>
        <InvasionOverlay />
      </StrictMode>,
    );
    expect(screen.getAllByRole("dialog", { name: /^Invasion of / })).toHaveLength(1);
    expect(
      screen.getByRole("article", { name: "Planet card" }),
    ).toBeInTheDocument();
    expect(mocks.invalidate).toHaveBeenCalledTimes(1);
    expect(mocks.actions.next).not.toHaveBeenCalled();
  });

  it("skips the fullscreen scene for a simple tactical invasion (landing stays in the action panel)", () => {
    mocks.state = {
      tacticalStep: "INVASION",
      activeInvasion: { phase: "COMMIT" },
      speaker: null,
    };
    mocks.view = makeView({ phase: "COMMIT", simple: true });
    render(<InvasionOverlay />);
    expect(screen.queryByRole("dialog", { name: /^Invasion of / })).toBeNull();
    // Not the component trivial skip either: the attacker lands in the panel.
    expect(mocks.actions.next).not.toHaveBeenCalled();
  });

  it("returns to the tactical invasion scene after the ground battle closes", () => {
    mocks.state = {
      tacticalStep: "INVASION",
      activeInvasion: { phase: "GROUND_COMBAT" },
      activeCombat: { id: "c1" },
      speaker: null,
    };
    mocks.view = makeView({
      phase: "GROUND_COMBAT",
      planets: [makeView().planets[0]],
      combatPlanets: ["horizon"],
      inCombat: true,
    });
    const { rerender } = render(
      <StrictMode>
        <InvasionOverlay />
      </StrictMode>,
    );
    expect(
      screen.getByRole("dialog", { name: /^Invasion of / }),
    ).toBeInTheDocument();

    // Ground battle closed: the battle window is gone and the invasion scene is in front.
    mocks.state = {
      tacticalStep: "INVASION",
      activeInvasion: { phase: "GROUND_COMBAT" },
      activeCombat: null,
      speaker: null,
    };
    mocks.view = makeView({
      phase: "GROUND_COMBAT",
      planets: [makeView().planets[0]],
      combatPlanets: ["horizon"],
      inCombat: false,
    });
    rerender(
      <StrictMode>
        <InvasionOverlay />
      </StrictMode>,
    );
    expect(
      screen.getByRole("dialog", { name: /^Invasion of / }),
    ).toBeInTheDocument();
  });

  it("hides a trivial component invasion and advances it once (StrictMode)", async () => {
    mocks.state = {
      tacticalStep: null,
      activeInvasion: { phase: "COMMIT" },
      speaker: null,
    };
    mocks.view = makeView({
      source: "leaders:yinhero",
      phase: "COMMIT",
      planets: [],
      defense: [],
    });
    render(
      <StrictMode>
        <InvasionOverlay />
      </StrictMode>,
    );
    await waitFor(() => expect(mocks.actions.next).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("dialog", { name: /^Invasion of / })).toBeNull();
  });
});
