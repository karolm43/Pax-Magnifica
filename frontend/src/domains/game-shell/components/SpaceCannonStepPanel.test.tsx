import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SpaceCannonStepPanel } from "./SpaceCannonStepPanel";

type Side = {
  faction: string;
  playerId: string;
  shooters: Array<Record<string, unknown>>;
  extraDice: never[];
  totalDice: number;
  expectedHits: number;
  targets: string[];
  glsExhaustAvailable: boolean;
};

const mocks = vi.hoisted(() => {
  const side = {
    faction: "sol",
    playerId: "p1",
    shooters: [
      {
        baseType: "pds",
        asyncId: "pds",
        name: "PDS",
        count: 1,
        hitsOn: 6,
        dicePerUnit: 1,
        totalDice: 1,
        expectedHits: 0.17,
        position: "000",
        zone: "pl",
        deep: false,
        remote: false,
        key: "pds-000-pl",
        plasmaDice: 0,
      },
    ],
    extraDice: [] as never[],
    totalDice: 1,
    expectedHits: 0.17,
    targets: ["p2"],
    // PAX: the backend says the official GLS exhaust must not be offered.
    glsExhaustAvailable: false as boolean,
  } satisfies Side;
  return { side, editor: {} };
});

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g" }) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({ invalidateQueries: vi.fn() }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { activeTurnPlayer: "red", activePlayer: "red" } }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useSpaceCannon: () => ({
    data: {
      position: "000",
      isOpen: true,
      resolved: false,
      queue: ["sol"],
      responded: [],
      current: "sol",
      sides: [mocks.side],
      pending: null,
      targetShips: [],
      log: [],
    },
  }),
  useBoardEditor: () => mocks.editor,
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    tiles: {},
    playerData: [
      {
        faction: "sol",
        color: "red",
        discordId: "d1",
        techs: [],
        exhaustedTechs: [],
        techEffects: [],
      },
    ],
  }),
}));
vi.mock("@/state/appStore", () => ({
  useSettingsStore: Object.assign(
    (selector: (state: unknown) => unknown) =>
      selector({
        settings: { showPDSLayer: true },
        handlers: { togglePdsMode: vi.fn() },
      }),
    {
      getState: () => ({
        settings: { showPDSLayer: true },
        handlers: { togglePdsMode: vi.fn() },
      }),
    },
  ),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: { network: false } }),
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => ({ faction: "sol", color: "red" }),
}));
vi.mock("@/domains/dice/HoldRollButton", () => ({
  HoldRollButton: ({ children }: { children?: React.ReactNode }) => (
    <button type="button">{children}</button>
  ),
}));
vi.mock("@/domains/dice/diceStage", () => ({
  soloHold: () => () => undefined,
  useDiceStage: () => ({ throwDice: () => ({ pauseMs: 0 }) }),
}));
vi.mock("@/domains/invasion/invasionUi", () => ({
  useHitDecider: () => () => ({ mine: true, decider: "sol" }),
  usePlayerLook: () => () => ({ rgb: "#fff" }),
}));
vi.mock("@/domains/invasion/hitDecider", () => ({
  decidesForNeutral: () => false,
}));
vi.mock("@/shared/ui/ExtraDicePicker", () => ({
  defaultPicks: () => ({}),
  extraByGroup: () => ({}),
  ExtraDicePicker: () => null,
}));
vi.mock("@/shared/ui/Unit", () => ({ Unit: () => null }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({
  CircularFactionIcon: () => null,
}));
vi.mock("@/shared/ui/PlayerTag", () => ({
  PlayerTag: ({ known }: { known?: { name?: string } }) => (
    <span>{known?.name}</span>
  ),
}));
vi.mock("@/shared/ui/ActiveTechs/ActiveTechs", () => ({
  ActiveTechs: () => null,
}));
vi.mock("./SpaceCannonParts", () => ({
  usePlayerLookup: () => (key: string) => ({
    name: key.toUpperCase(),
    rgb: "#fff",
    colorAlias: "red",
  }),
  zoneLabel: () => "",
  AssignHits: () => null,
  DiceRolls: () => null,
  SpaceCannonLog: () => null,
}));

const glsToggle = () =>
  screen.queryByRole("button", { name: /Exhaust Graviton Laser System/ });

describe("SpaceCannonStepPanel Graviton Laser System toggle", () => {
  beforeEach(() => {
    mocks.side.glsExhaustAvailable = false;
  });

  it("hides the toggle when the backend says the official exhaust is unavailable (PAX)", () => {
    render(<SpaceCannonStepPanel />);
    expect(glsToggle()).toBeNull();
    // The rest of the turn card is there: only the dead move is gone.
    expect(
      screen.getByRole("button", { name: /Fire Space Cannon/ }),
    ).toBeInTheDocument();
  });

  it("shows the toggle when the official exhaust is available", () => {
    mocks.side.glsExhaustAvailable = true;
    render(<SpaceCannonStepPanel />);
    expect(glsToggle()).toHaveAttribute("aria-pressed", "false");
  });
});
