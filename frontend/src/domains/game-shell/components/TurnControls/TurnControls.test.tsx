/*
 * T-0634: the action-phase turn panel keeps its size off-turn. Every seated player
 * gets the same buttons and hint slot during the action phase; off-turn the buttons
 * are disabled and the hint slot names the turn player ("Turn - <player>").
 */
import { fireEvent, render, renderHook, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  gameState: {} as Record<string, unknown>,
  players: [] as Record<string, unknown>[],
  expeditions: {} as Record<string, unknown>,
  setEndTurnHandler: vi.fn(),
}));

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.gameState }),
}));
vi.mock("@/api/usePlayerData", () => ({
  usePlayerData: () => ({
    data: { playerData: mocks.players, expeditions: mocks.expeditions },
  }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({
    playStrategyCard: vi.fn(),
    passTurn: vi.fn(() => Promise.resolve()),
    endTurn: vi.fn(() => Promise.resolve()),
    playComponentAction: vi.fn(),
    forgeRelic: vi.fn(),
    nextPlayer: vi.fn(),
    phaseStep: vi.fn(),
    skipPhase: vi.fn(),
    skipPlayer: vi.fn(),
  }),
  useStrategyCards: () => ({ data: [] }),
}));
vi.mock("@/api/useTechnology", () => ({
  useTechnologyAbilities: () => ({ data: [] }),
}));
vi.mock("@/api/useRelics", () => ({
  useForgeOptions: () => ({ data: [] }),
}));
vi.mock("@/api/useFactionComponents", () => ({
  useFactionComponentPlayability: () => ({ data: [] }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({
    data: { network: true, authenticated: true, player_id: "p1", host: false },
  }),
}));
vi.mock("@/domains/network/useIsSpectator", () => ({
  useIsSpectator: () => false,
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ playerData: mocks.players, tiles: {} }),
}));
vi.mock("@/state/appStore", () => ({
  useAppStore: (selector: (state: Record<string, unknown>) => unknown) =>
    selector({
      activateMode: false,
      toggleActivateMode: vi.fn(),
      activateRequest: null,
      clearActivateRequest: vi.fn(),
      transactionOpen: false,
      setTransactionOpen: vi.fn(),
      setTransactionAvailable: vi.fn(),
      setEndTurnHandler: mocks.setEndTurnHandler,
    }),
  useSettingsStore: (selector: (state: Record<string, unknown>) => unknown) =>
    selector({ settings: { skipPhases: false } }),
}));
vi.mock("@/hooks/useDraggablePanel", () => ({
  useDraggablePanel: () => ({
    style: {},
    onHandlePointerDown: vi.fn(),
    isDragging: false,
    reset: vi.fn(),
    ref: () => {},
    el: null,
    isMoved: false,
  }),
}));
vi.mock("@/hooks/useHudMetric", () => ({ useHudMetric: () => {} }));
vi.mock("@/hooks/useDecisionZone", () => ({ useDomPresence: () => false }));
vi.mock("@/domains/map/useConfirmAndActivate", () => ({
  useConfirmAndActivate: () => vi.fn(() => Promise.resolve(true)),
}));
vi.mock("@/domains/navigation/useTableView", () => ({
  useStepAside: () => ({ aside: false, folded: false, toggle: vi.fn() }),
}));
vi.mock("@/domains/navigation/FoldTab", () => ({ FoldTab: () => null }));
vi.mock("@/shared/ui/AppModal", () => ({ AppModal: () => null }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({
  CircularFactionIcon: () => null,
}));
vi.mock("@/domains/thunders-edge/ExpeditionModal", () => ({
  ExpeditionModal: () => null,
}));
vi.mock("@/domains/cards/components/ComponentInfo", () => ({
  ComponentInfoButton: () => null,
}));
vi.mock("./ReactionSettings", () => ({ ReactionSettings: () => null }));
vi.mock("./TransactionModal", () => ({ TransactionModal: () => null }));
vi.mock("./ActionCardPlayModal", () => ({ ActionCardPlayModal: () => null }));
vi.mock("./TechnologyUseModal", () => ({ TechnologyUseModal: () => null }));
vi.mock("./LegendaryUseModal", () => ({ LegendaryUseModal: () => null }));
vi.mock("./FactionComponentUseModal", () => ({
  FactionComponentUseModal: () => null,
}));

import { TurnControls } from "./TurnControls";
import { useTurnActions } from "./useTurnActions";

type Seat = Record<string, unknown>;

function seat(
  color: string,
  discordId: string,
  faction: string,
  displayName: string,
  active: boolean,
): Seat {
  return {
    discordId,
    faction,
    color,
    displayName,
    playerName: displayName,
    active,
    passed: false,
    tookActionThisTurn: false,
    actionsLeft: 1,
  };
}

/** Network game: the desk player is always p1 (red); the active turn may be anyone. */
function setTurn(
  activeTurnPlayer: "red" | "blue",
  over: { red?: Seat; blue?: Seat } = {},
) {
  mocks.gameState = {
    phase: "action",
    activeTurnPlayer,
    pendingWindow: null,
    activeSystem: null,
    quickReactionWindows: undefined,
    activeCombat: null,
  };
  mocks.players = [
    {
      ...seat("red", "p1", "sol", "Red", activeTurnPlayer === "red"),
      ...over.red,
    },
    {
      ...seat("blue", "p2", "hacan", "Blue", activeTurnPlayer === "blue"),
      ...over.blue,
    },
  ];
}

const renderPanel = () =>
  render(
    <MemoryRouter>
      <TurnControls />
    </MemoryRouter>,
  );

const passButton = () => screen.getByRole("button", { name: /^pass$/i });
const endTurnButton = () => screen.getByRole("button", { name: /^end turn$/i });

beforeEach(() => {
  setTurn("red");
  mocks.expeditions = {};
  mocks.setEndTurnHandler.mockClear();
});

// The wheel shows these on every blocked button (T-0867): the reason must be the real one.
describe("why an action cannot start now", () => {
  const why = () => renderHook(() => useTurnActions(), { wrapper: MemoryRouter }).result.current!.why;

  it.each([
    ["another player's turn", () => setTurn("blue"), "Wait - Blue is taking a turn"],
    ["another player's tactical action", () => { setTurn("blue"); mocks.gameState.activeSystem = "101"; }, "Wait - Blue is taking a turn"],
    ["another phase", () => { mocks.gameState.phase = "strategy"; }, "Wait for the Action phase"],
    ["the own tactical action", () => { mocks.gameState.activeSystem = "101"; }, "Finish your tactical action first"],
    ["an open secondary", () => { mocks.gameState.pendingWindow = { windowType: "STRATEGY_SECONDARY" }; }, "Wait - every player must decide on the secondary first"],
    ["an open reaction", () => { mocks.gameState.pendingWindow = { windowType: "REACTION" }; }, "Wait - a reaction window is open"],
    ["the action already taken", () => setTurn("red", { red: { tookActionThisTurn: true, actionsLeft: 0 } }), "You already acted this turn - End turn instead"],
  ])("%s", (_, set, reason) => {
    set();
    expect(why()).toMatchObject({ activate: reason, strategy: reason, component: reason });
  });

  it("says what the button does when an action can start", () => {
    expect(why().activate).toMatch(/^Activate a system/);
    expect(why().strategy).toMatch(/^Play your strategy card/);
    expect(why().component).toMatch(/^No component with an action is ready/);
  });
});

describe("TurnControls action panel stays the same size off-turn (T-0634)", () => {
  it("offers a scroll cue until the bottom of a short turn panel is reached", () => {
    renderPanel();
    const panel = screen.getByRole("button", { name: /activate system/i }).closest('[data-window-slot="turn-actions"]')!;
    Object.defineProperties(panel, {
      clientHeight: { value: 250 },
      scrollHeight: { value: 350 },
    });
    fireEvent.scroll(panel);
    fireEvent.click(screen.getByRole("button", { name: /more below/i }));
    expect(panel.scrollTop).toBeGreaterThan(0);
    fireEvent.scroll(panel);
    expect(screen.queryByRole("button", { name: /more below/i })).toBeNull();
  });

  it("on another player's turn: the same buttons exist, all disabled, and the line names the turn player", () => {
    setTurn("blue");
    renderPanel();

    expect(passButton()).toBeDisabled();
    expect(endTurnButton()).toBeDisabled();
    // Every action-phase button is visible but greyed off-turn.
    for (const name of [/activate system/i, /^component$/i, /^transaction$/i]) {
      expect(screen.getByRole("button", { name })).toBeDisabled();
    }
    expect(screen.getByText("Turn - Blue")).toBeInTheDocument();
  });

  it("on my turn: buttons follow their existing conditions and no Turn - line is shown", () => {
    setTurn("red");
    renderPanel();

    // Pass is available at the start of my turn; End turn still waits for an action or a pass.
    expect(passButton()).toBeEnabled();
    expect(screen.getByRole("button", { name: /^transaction$/i })).toBeEnabled();
    expect(screen.getByRole("button", { name: /activate system/i })).toBeEnabled();
    expect(endTurnButton()).toBeDisabled();
    expect(screen.queryByText(/^Turn - /)).not.toBeInTheDocument();
  });

  it("after I pass on my turn: Pass is disabled and End turn hands over", () => {
    setTurn("red", { red: { passed: true } });
    renderPanel();

    expect(passButton()).toBeDisabled();
    expect(endTurnButton()).toBeEnabled();
    expect(screen.getByText("You passed. Press End turn.")).toBeInTheDocument();
  });

  it("while the held end-of-turn window is open: End turn is hidden (T-0863)", () => {
    setTurn("red", { red: { passed: true } });
    mocks.gameState = {
      ...mocks.gameState,
      pendingWindow: {
        windowType: "REACTION",
        context: { event: "turn", moment: "end" },
      },
    };
    renderPanel();

    expect(screen.queryByRole("button", { name: /^end turn$/i })).toBeNull();
  });

  it("forced end in the held state with window closed: End turn and Expedition work (T-0863)", () => {
    setTurn("red", {
      red: {
        passed: false,
        tookActionThisTurn: false,
        actionsLeft: 0,
        turnEndedEarly: true,
      },
    });
    mocks.expeditions = { tradeGoods: { completedBy: null } };
    renderPanel();

    expect(endTurnButton()).toBeEnabled();
    expect(screen.getByRole("button", { name: /^expedition$/i })).toBeEnabled();
    expect(passButton()).toBeDisabled();
    expect(passButton()).toHaveAttribute(
      "title",
      "The turn has ended — resolve its end-of-turn options instead of passing",
    );
    expect(mocks.setEndTurnHandler).toHaveBeenCalledWith(expect.any(Function));
  });

  it("disables End turn while a production decision is open (T-0863 closing)", () => {
    setTurn("red", { red: { tookActionThisTurn: true, actionsLeft: 0 } });
    mocks.gameState = {
      ...mocks.gameState,
      productionGrant: { system: "101", source: "Sling Relay" },
    };
    renderPanel();

    expect(endTurnButton()).toBeDisabled();
    expect(endTurnButton()).toHaveAttribute("title", "Finish the production decision first.");
    expect(mocks.setEndTurnHandler).toHaveBeenCalledWith(null);
  });

  it("disables End turn while Thunder's Edge is waiting to be placed (T-0863 closing)", () => {
    setTurn("red", { red: { tookActionThisTurn: true, actionsLeft: 0 } });
    mocks.gameState = {
      ...mocks.gameState,
      thundersEdge: { pendingPlacement: true },
    };
    renderPanel();

    expect(endTurnButton()).toBeDisabled();
    expect(endTurnButton()).toHaveAttribute("title", "Place Thunder's Edge first.");
  });

  it("after I passed while others play: the same buttons stay visible and disabled", () => {
    setTurn("blue", { red: { passed: true }, blue: { passed: false } });
    renderPanel();

    expect(passButton()).toBeDisabled();
    expect(endTurnButton()).toBeDisabled();
    expect(screen.getByText("Turn - Blue")).toBeInTheDocument();
  });
});
