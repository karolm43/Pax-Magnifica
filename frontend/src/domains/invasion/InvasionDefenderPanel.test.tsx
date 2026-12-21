import { StrictMode } from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { InvasionOverlay } from "./InvasionOverlay";
import type {
  InvasionPlanet,
  InvasionUnit,
  InvasionView,
} from "./useInvasion";

const mocks = vi.hoisted(() => ({
  state: {} as Record<string, unknown>,
  view: null as unknown,
  me: {
    network: true,
    player_id: "p2",
    host: false,
    spectator: false,
  } as {
    network: boolean;
    player_id: string | null;
    host: boolean;
    spectator: boolean;
  },
  desk: undefined as { faction: string; color: string; discordId: string } | undefined,
  players: [
    { faction: "sol", color: "red", discordId: "p1" },
    { faction: "hacan", color: "blue", discordId: "p2" },
    { faction: "letnev", color: "green", discordId: "p3" },
  ],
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
  battleStart: vi.fn(async () => {}),
  setBattleHidden: vi.fn(),
  setNotice: vi.fn(),
  fetchJson: vi.fn(() => Promise.resolve(null)),
  throwDice: vi.fn(),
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
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    planetIdToPlanetTile: {},
    tiles: {},
    playerData: mocks.players,
  }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: mocks.me }),
  useCanActAsFaction: () => (faction: string | null | undefined) => {
    if (!faction) return false;
    const player = mocks.players.find((p) => p.faction === faction);
    return mocks.me.player_id === player?.discordId;
  },
}));
vi.mock("@/domains/network/useIsSpectator", () => ({
  useIsSpectator: () => mocks.me.spectator === true,
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => mocks.desk,
}));
vi.mock("@/domains/game-shell/components/KeyMoments/heroBoardFx", () => ({
  useHeroFx: (selector: (state: { stageBusy: boolean }) => unknown) =>
    selector({ stageBusy: false }),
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
    phase: "BOMBARDMENT",
    position: "101",
    attacker: "sol",
    cargo: [],
    planets: [planet("horizon")],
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

const baseState = (over: Record<string, unknown> = {}) => ({
  activeInvasion: { phase: "BOMBARDMENT" },
  tacticalStep: "INVASION",
  invasionResolved: false,
  reactionPause: null,
  heldPlay: null,
  pendingWindow: null,
  pendingOffers: [],
  activeCombat: null,
  activeExploration: null,
  activeTurnPlayer: "red",
  activePlayer: "red",
  speaker: null,
  ...over,
});

const scene = () => screen.queryByRole("dialog", { name: /^Invasion of / });

beforeEach(() => {
  mocks.state = baseState();
  mocks.view = makeView();
  mocks.me = { network: true, player_id: "p2", host: false, spectator: false };
  mocks.desk = { faction: "hacan", color: "blue", discordId: "p2" };
  for (const fn of Object.values(mocks.actions)) {
    fn.mockReset();
    fn.mockResolvedValue(undefined);
  }
  mocks.battleStart.mockReset().mockResolvedValue(undefined);
  mocks.setBattleHidden.mockReset();
  mocks.setNotice.mockReset();
  mocks.fetchJson.mockReset();
  mocks.throwDice.mockReset();
});

describe("InvasionOverlay network seats (T-0665 - same scene for defenders)", () => {
  it("remote defender sees the scene and uses bombardment casualty assignment", async () => {
    mocks.view = makeView({
      phase: "BOMBARDMENT",
      planets: [
        planet("horizon", {
          forces: {
            hacan: [unit("infantry", "gf", "Infantry", 2)],
            sol: [unit("infantry", "gf", "Infantry", 1)],
          },
        }),
      ],
      bombard: {
        plasmaDice: 0,
        extraDice: [],
        groups: [],
        targets: ["horizon"],
        defenders: {},
        done: true,
        pending: [
          {
            planet: "horizon",
            defender: "hacan",
            hits: 1,
            required: 1,
            cancels: 1,
          },
        ],
      },
    });
    render(
      <StrictMode>
        <InvasionOverlay />
      </StrictMode>,
    );
    const panel = scene();
    expect(panel).not.toBeNull();
    const assign = screen.getByRole("group", { name: "Bombardment" });
    expect(panel).toContainElement(assign);
    fireEvent.click(within(assign).getByRole("button", { name: "Auto" }));
    const confirm = within(assign).getByRole("button", { name: /^Confirm \d+\/\d+$/ });
    expect(confirm).toBeEnabled();
    fireEvent.click(confirm);
    await waitFor(() =>
      expect(mocks.actions.assignBombard).toHaveBeenCalledWith(
        "horizon",
        "hacan",
        expect.anything(),
      ),
    );
  });

  it("the Speaker answering for neutral units sees and uses the same assignment", async () => {
    mocks.state = baseState({ speaker: "blue" });
    mocks.me = { network: true, player_id: "p2", host: false, spectator: false };
    mocks.desk = { faction: "hacan", color: "blue", discordId: "p2" };
    mocks.view = makeView({
      phase: "BOMBARDMENT",
      planets: [
        planet("horizon", {
          owner: null,
          forces: {
            neutral: [unit("infantry", "gf", "Infantry", 2)],
            sol: [unit("infantry", "gf", "Infantry", 1)],
          },
        }),
      ],
      bombard: {
        plasmaDice: 0,
        extraDice: [],
        groups: [],
        targets: ["horizon"],
        defenders: {},
        done: true,
        pending: [
          {
            planet: "horizon",
            defender: "neutral",
            hits: 1,
            required: 1,
            cancels: 1,
          },
        ],
      },
    });
    render(<InvasionOverlay />);
    expect(scene()).not.toBeNull();
    const assign = screen.getByRole("group", { name: "Bombardment" });
    fireEvent.click(within(assign).getByRole("button", { name: "Auto" }));
    fireEvent.click(
      within(assign).getByRole("button", { name: /^Confirm \d+\/\d+$/ }),
    );
    await waitFor(() =>
      expect(mocks.actions.assignBombard).toHaveBeenCalledWith(
        "horizon",
        "neutral",
        expect.anything(),
      ),
    );
  });

  it("remote defender sees and can use Space Cannon Defense Fire and Don't fire", async () => {
    mocks.state = baseState({
      activeInvasion: { phase: "SPACE_CANNON_DEFENSE" },
    });
    mocks.view = makeView({
      phase: "SPACE_CANNON_DEFENSE",
      planets: [
        planet("horizon", {
          hasSpaceCannon: true,
          forces: { sol: [unit("infantry", "gf", "Infantry", 2)] },
          structures: { hacan: [unit("pds", "pds", "PDS", 1)] },
        }),
      ],
      defense: [
        {
          planet: "horizon",
          shooters: [
            {
              baseType: "pds",
              asyncId: "pds",
              name: "PDS",
              owner: "hacan",
              count: 1,
              hitsOn: 6,
              dicePerUnit: 1,
              key: "pds-horizon",
              plasmaDice: 0,
            },
          ],
          extraDice: [],
          status: "open",
          hits: 0,
          required: 0,
        },
      ],
    });
    render(<InvasionOverlay />);
    expect(scene()).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Fire" }));
    await waitFor(() =>
      expect(mocks.actions.defenseFire).toHaveBeenCalledWith("horizon", null),
    );
    fireEvent.click(screen.getByRole("button", { name: "Don't fire" }));
    await waitFor(() =>
      expect(mocks.actions.defensePass).toHaveBeenCalledWith("horizon"),
    );
  });

  it("hides attacker-only controls from the defender seat", () => {
    mocks.view = makeView({
      phase: "BOMBARDMENT",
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
    render(<InvasionOverlay />);
    expect(scene()).not.toBeNull();
    expect(screen.queryByRole("button", { name: /Roll bombardment/ })).toBeNull();
    expect(screen.getByText(/Waiting for the attacker to bombard/)).toBeInTheDocument();
  });

  it("spectators and bystanders see nothing; the turn player keeps the attacker scene", () => {
    mocks.me = { network: true, player_id: null, host: false, spectator: true };
    mocks.desk = undefined;
    const spectator = render(<InvasionOverlay />);
    expect(spectator.container).toBeEmptyDOMElement();
    expect(scene()).toBeNull();
    spectator.unmount();

    // Bystander seat (letnev, not involved in the Sol/Hacan invasion).
    mocks.me = { network: true, player_id: "p3", host: false, spectator: false };
    mocks.desk = { faction: "letnev", color: "green", discordId: "p3" };
    const bystander = render(<InvasionOverlay />);
    expect(bystander.container).toBeEmptyDOMElement();
    expect(scene()).toBeNull();
    bystander.unmount();

    // Turn player: the same fullscreen scene with attacker controls.
    mocks.me = { network: true, player_id: "p1", host: false, spectator: false };
    mocks.desk = { faction: "sol", color: "red", discordId: "p1" };
    mocks.view = makeView({
      phase: "BOMBARDMENT",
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
    render(<InvasionOverlay />);
    expect(scene()).not.toBeNull();
    expect(
      screen.getByRole("button", { name: /Roll bombardment/ }),
    ).toBeInTheDocument();
  });
});
