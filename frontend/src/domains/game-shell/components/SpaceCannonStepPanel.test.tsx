import { render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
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
  return {
    side,
    editor: {},
    me: { network: false } as { network: boolean },
    desk: { faction: "sol", color: "red" } as { faction: string; color: string },
    panel: {
      position: "000",
      isOpen: true,
      resolved: false,
      queue: ["sol"],
      responded: [],
      current: "sol",
      sides: [side],
      pending: null,
      targetShips: [],
      log: [],
      paused: false as boolean,
    },
  };
});

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g" }) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({ invalidateQueries: vi.fn() }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { activeTurnPlayer: "red", activePlayer: "red" } }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useSpaceCannon: () => ({ data: mocks.panel }),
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
  useNetworkMe: () => ({ data: mocks.me }),
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => mocks.desk,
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
    mocks.panel.paused = false;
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

/**
 * T-0437 (docs/audit/2026-12-09/WINDOWS_REVIEW.md N4): on a short tactical window the turn card
 * sat under the fold, a sliver under "Your Space Cannon". The viewer's turn is one group that
 * scrolls itself into view when it opens.
 */
describe("SpaceCannonStepPanel turn card stays in view", () => {
  it("scrolls the viewer's turn group into view when the turn opens", () => {
    const scrollIntoView = vi.fn();
    Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
      value: scrollIntoView,
      configurable: true,
    });
    try {
      render(<SpaceCannonStepPanel />);
      const turn = screen.getByRole("group", { name: "Your Space Cannon turn: SOL" });
      // The whole turn card is inside the group, Fire included.
      expect(
        within(turn).getByRole("button", { name: /Fire Space Cannon/ }),
      ).toBeInTheDocument();
      expect(scrollIntoView).toHaveBeenCalledTimes(1);
      expect(scrollIntoView.mock.contexts[0]).toBe(turn);
      expect(scrollIntoView).toHaveBeenCalledWith({ block: "nearest", inline: "nearest" });
    } finally {
      delete (HTMLElement.prototype as { scrollIntoView?: unknown }).scrollIntoView;
    }
  });

  it("still scrolls when the turn becomes this seat's after the panel opened", () => {
    mocks.panel.paused = false;
    const scrollIntoView = vi.fn();
    Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
      value: scrollIntoView,
      configurable: true,
    });
    // Network game, the desk seat not known as Sol yet: no turn card, nothing to scroll to.
    mocks.me = { network: true };
    mocks.desk = { faction: "letnev", color: "blue" };
    try {
      const { rerender } = render(<SpaceCannonStepPanel />);
      expect(screen.queryByRole("group", { name: /Your Space Cannon turn/ })).toBeNull();
      expect(scrollIntoView).not.toHaveBeenCalled();
      // The seat resolves to Sol: same shooter, but now it is ours.
      mocks.desk = { faction: "sol", color: "red" };
      rerender(<SpaceCannonStepPanel />);
      const turn = screen.getByRole("group", { name: "Your Space Cannon turn: SOL" });
      expect(scrollIntoView).toHaveBeenCalledTimes(1);
      expect(scrollIntoView.mock.contexts[0]).toBe(turn);
    } finally {
      mocks.me = { network: false };
      mocks.desk = { faction: "sol", color: "red" };
      delete (HTMLElement.prototype as { scrollIntoView?: unknown }).scrollIntoView;
    }
  });
});

/**
 * T-0575: while a Space Cannon hit assignment waits at a destruction offer (e.g. Metali Void
 * Shielding), the server refuses fire / pass (422). The panel hides the shooter's banner and
 * turn card and shows a waiting note instead; the controls return once the offer is answered.
 */
describe("SpaceCannonStepPanel paused at a destruction offer", () => {
  beforeEach(() => {
    mocks.me = { network: false };
    mocks.desk = { faction: "sol", color: "red" };
    mocks.panel.paused = false;
  });
  afterEach(() => {
    mocks.panel.paused = false;
  });

  it("hides fire / pass and the shooter banner while paused, showing a waiting note", () => {
    mocks.panel.paused = true;
    render(<SpaceCannonStepPanel />);
    expect(
      screen.queryByRole("button", { name: /Fire Space Cannon/ }),
    ).toBeNull();
    expect(screen.queryByRole("button", { name: /Don't fire/ })).toBeNull();
    expect(
      screen.queryByRole("group", { name: /Your Space Cannon turn/ }),
    ).toBeNull();
    expect(screen.getByRole("status")).toHaveTextContent(
      /waiting for the destruction offer to be answered/i,
    );
  });

  it("shows fire / pass and the shooter banner again once the pause clears", () => {
    mocks.panel.paused = false;
    render(<SpaceCannonStepPanel />);
    expect(
      screen.getByRole("button", { name: /Fire Space Cannon/ }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Don't fire/ }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("group", { name: "Your Space Cannon turn: SOL" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(/Your Space Cannon/);
  });
});
