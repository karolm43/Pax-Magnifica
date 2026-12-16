import { StrictMode } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { InvasionOverlay } from "./InvasionOverlay";
import type { InvasionView } from "./useInvasion";

const mocks = vi.hoisted(() => ({
  state: {} as Record<string, unknown>,
  view: null as unknown,
  actions: {
    next: vi.fn(async () => {}),
  },
}));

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
vi.mock("./useInvasion", () => ({
  useInvasion: () => ({ data: mocks.view }),
  useInvasionActions: () => mocks.actions,
}));
vi.mock("@/ds", () => ({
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
  mocks.actions.next.mockReset().mockResolvedValue(undefined);
});

describe("InvasionOverlay (component invasions outside the tactical step)", () => {
  it("shows the component invasion window when the tactical step is not INVASION", () => {
    render(<InvasionOverlay />);
    expect(
      screen.getByRole("dialog", { name: /^Invasion of / }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("article", { name: "Planet card" }),
    ).toBeInTheDocument();
  });

  it("stays hidden for a tactical-action invasion (the action panel owns it)", () => {
    mocks.state = {
      tacticalStep: "INVASION",
      activeInvasion: { phase: "SPACE_CANNON_DEFENSE" },
      speaker: null,
    };
    render(<InvasionOverlay />);
    expect(screen.queryByRole("dialog", { name: /^Invasion of / })).toBeNull();
    expect(mocks.actions.next).not.toHaveBeenCalled();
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
