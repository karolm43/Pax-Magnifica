/*
 * T-0634: the action-phase turn panel keeps its size off-turn. Every seated player
 * gets the same buttons and hint slot during the action phase; off-turn the buttons
 * are disabled and the hint slot names the turn player ("Turn - <player>").
 */
import { StrictMode, type ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, renderHook, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  gameState: {} as Record<string, unknown>,
  players: [] as Record<string, unknown>[],
  expeditions: {} as Record<string, unknown>,
  document: {} as Record<string, unknown>,
  setEndTurnHandler: vi.fn(),
  endTurn: vi.fn(() => Promise.resolve()),
  /** The host with Settings -> Testing on. */
  hostTools: false,
}));

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.gameState }),
}));
vi.mock("@/api/usePlayerData", () => ({
  // Like the real query: the same document object until something in it changes.
  usePlayerData: () => {
    const { document, players, expeditions } = mocks;
    if (document.playerData !== players || document.expeditions !== expeditions)
      mocks.document = { playerData: players, expeditions };
    return { data: mocks.document };
  },
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({
    playStrategyCard: vi.fn(),
    passTurn: vi.fn(() => Promise.resolve()),
    endTurn: mocks.endTurn,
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
    data: { network: true, authenticated: true, player_id: "p1", host: mocks.hostTools },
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
    selector({ settings: { skipPhases: mocks.hostTools } }),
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
vi.mock("@/shared/ui/AppModal", () => ({
  AppModal: ({ opened, children }: { opened: boolean; children: ReactNode }) => opened ? children : null,
}));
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

import { soundForClick } from "@/shared/audio/uiSounds";
import { TurnControls } from "./TurnControls";
import { asksPlayer } from "./expeditionButton";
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

/** `GET /bot/thunders-edge`: the server's word on the expedition. */
const askServer = vi.fn<() => Promise<Response>>();
const answer = (canPerform: boolean, blockReason = "") =>
  new Response(JSON.stringify({ canPerform, blockReason }));

let client: QueryClient;
const wrapper = ({ children }: { children: ReactNode }) => (
  <StrictMode>
    <QueryClientProvider client={client}>
      <MemoryRouter>{children}</MemoryRouter>
    </QueryClientProvider>
  </StrictMode>
);
const renderPanel = () => render(<TurnControls />, { wrapper });

const passButton = () => screen.getByRole("button", { name: /^pass$/i });
const endTurnButton = () => screen.getByRole("button", { name: /^end turn$/i });

beforeEach(() => {
  setTurn("red");
  mocks.expeditions = {};
  mocks.setEndTurnHandler.mockClear();
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  askServer.mockReset().mockImplementation(() => Promise.resolve(answer(true)));
  vi.stubGlobal("fetch", askServer);
});
afterEach(() => vi.unstubAllGlobals());

describe("one expedition per turn (T-0874)", () => {
  const DONE = "You already performed an expedition this turn.";
  const acted = { tookActionThisTurn: true, actionsLeft: 0 };
  const button = () => screen.getByRole("button", { name: /^expedition$/i });
  const settle = () => act(() => new Promise((done) => setTimeout(done, 20)));
  beforeEach(() => {
    mocks.expeditions = { tradeGoods: { completedBy: null }, fiveRes: { completedBy: null } };
  });

  it("closes the button after the expedition and opens it again on the next turn", async () => {
    setTurn("red", { red: acted });
    const { rerender } = renderPanel();
    await waitFor(() => expect(button()).toBeEnabled());

    askServer.mockImplementation(() => Promise.resolve(answer(false, DONE)));
    mocks.expeditions = { ...mocks.expeditions, fiveRes: { completedBy: "sol" } };
    rerender(<TurnControls />);
    await waitFor(() => expect(button()).toHaveAttribute("title", DONE));
    expect(button()).toBeDisabled();

    setTurn("blue");
    rerender(<TurnControls />);
    await settle();
    askServer.mockImplementation(() => Promise.resolve(answer(true)));
    setTurn("red", { red: acted });
    rerender(<TurnControls />);
    await waitFor(() => expect(button()).toBeEnabled());
  });

  it("ignores an answer about the state before the change", async () => {
    let early!: (response: Response) => void;
    askServer.mockImplementation(() => new Promise((resolve) => { early = resolve; }));
    setTurn("red", { red: acted });
    const { rerender } = renderPanel();
    await settle();

    askServer.mockImplementation(() => Promise.resolve(answer(false, DONE)));
    mocks.expeditions = { ...mocks.expeditions };
    rerender(<TurnControls />);
    await settle();
    early(answer(true));
    await settle();
    expect(button()).toBeDisabled();
    expect(button()).toHaveAttribute("title", DONE);
  });

  it("stays closed while the answer is loading, also with an older yes at hand", async () => {
    client.setQueryData(["thundersEdge"], { canPerform: true, blockReason: "" });
    askServer.mockImplementation(() => new Promise(() => {}));
    setTurn("red", { red: acted });
    renderPanel();
    expect(button()).toBeDisabled();
    await settle();
    expect(button()).toBeDisabled();
    expect(button()).toHaveAttribute("title", expect.stringMatching(/^Checking/));
  });

  it("stays closed when the answer failed, also with an older yes at hand", async () => {
    client.setQueryData(["thundersEdge"], { canPerform: true, blockReason: "" });
    askServer.mockImplementation(() => Promise.resolve(new Response("", { status: 500 })));
    setTurn("red", { red: acted });
    renderPanel();
    await waitFor(() => expect(button()).toHaveAttribute("title", expect.stringMatching(/^Could not check/)));
    expect(button()).toBeDisabled();
  });

  it("recovers after a failed answer once the server answers again, with no change in the game", async () => {
    askServer.mockImplementation(() => Promise.resolve(new Response("", { status: 500 })));
    setTurn("red", { red: acted });
    renderPanel();
    await waitFor(() => expect(button()).toHaveAttribute("title", expect.stringMatching(/^Could not check/)));
    askServer.mockImplementation(() => Promise.resolve(answer(true)));
    await waitFor(() => expect(button()).toBeEnabled(), { timeout: 4000 });
  });

  it("does not take the active player's yes for a player who is not active", async () => {
    client.setQueryData(["thundersEdge"], { canPerform: true, blockReason: "" });
    setTurn("blue", { red: acted, blue: acted });
    renderPanel();
    await settle();
    expect(button()).toBeDisabled();
    expect(button()).toHaveAttribute("title", "Wait - Blue is taking a turn");
    expect(askServer).not.toHaveBeenCalled();
  });

  it.each([
    ["after a pass", { passed: true, actionsLeft: 0 }, null],
    ["in the held end-of-turn window", acted, { windowType: "REACTION", context: { event: "turn", moment: "end" } }],
  ])("is possible %s", async (_, red, pendingWindow) => {
    setTurn("red", { red });
    mocks.gameState.pendingWindow = pendingWindow;
    renderPanel();
    await waitFor(() => expect(button()).toBeEnabled());
  });
});

// The wheel shows these on every blocked button (T-0867): the reason must be the real one.
describe("why an action cannot start now", () => {
  const why = () => renderHook(() => useTurnActions(), { wrapper }).result.current!.why;

  it.each([
    ["another player's turn", () => setTurn("blue"), "Wait - Blue is taking a turn"],
    ["another player's tactical action", () => { setTurn("blue"); mocks.gameState.activeSystem = "101"; }, "Wait - Blue is taking a turn"],
    ["another phase", () => { mocks.gameState.phase = "strategy"; }, "Wait for the Action phase"],
    ["the own tactical action", () => { mocks.gameState.activeSystem = "101"; }, "Finish your tactical action first"],
    ["an open secondary", () => { mocks.gameState.pendingWindow = { windowType: "STRATEGY_SECONDARY" }; }, "Wait - every player must decide on the secondary first"],
    ["an open reaction", () => { mocks.gameState.pendingWindow = { windowType: "REACTION" }; }, "Wait - a reaction window is open"],
    ["a protective pause", () => { mocks.gameState.reactionPause = { eligible: ["p2"], passed: [] }; }, "Wait - a reaction window is open"],
    ["a card that waits for Sabotage", () => { mocks.gameState.heldPlay = { eligible: ["p2"], passed: [] }; }, "Wait - a reaction window is open"],
    ["a pause in another player's turn", () => { setTurn("blue"); mocks.gameState.reactionPause = { eligible: ["p1"], passed: ["p1"] }; }, "Wait - a reaction window is open"],
    ["the action already taken", () => setTurn("red", { red: { tookActionThisTurn: true, actionsLeft: 0 } }), "You already acted this turn - End turn instead"],
  ])("%s", (_, set, reason) => {
    set();
    expect(why()).toMatchObject({ activate: reason, strategy: reason, component: reason });
  });

  it("a pause: the same words whoever is asked, has passed or has a card", () => {
    const seen = [["p1"], ["p2"], ["p1", "p2"]].flatMap((eligible) =>
      [[], ["p1"]].map((passed) => {
        mocks.gameState.reactionPause = { eligible, passed };
        return why();
      }),
    );
    for (const line of seen) expect(line).toEqual(seen[0]);
    expect(seen[0].endTurn).toBe("Wait - a reaction window is open");
  });

  it("says what the button does when an action can start", () => {
    expect(why().activate).toMatch(/^Activate a system/);
    expect(why().strategy).toMatch(/^Play your strategy card/);
    expect(why().component).toMatch(/^No component with an action is ready/);
  });
});

describe("what ends the turn (T-0881)", () => {
  const actions = () => renderHook(() => useTurnActions(), { wrapper }).result;
  const windowOf = (currentResponderId: string) => ({
    windowType: "REACTION", currentResponderId, context: { event: "turn", moment: "end" },
  });

  it("an open end-of-turn window: my effects, or somebody else's", () => {
    setTurn("red", { red: { tookActionThisTurn: true, actionsLeft: 0, turnEndedEarly: true } });
    mocks.gameState.pendingWindow = windowOf("p1");
    expect(actions().current!.myEffects).toBe(true);
    mocks.gameState.pendingWindow = windowOf("p2");
    expect(actions().current!.myEffects).toBe(false);
  });

  it.each([null, undefined])("nobody known is asked (%s): not my effects", (responder) => {
    setTurn("red", { red: { tookActionThisTurn: true, actionsLeft: 0, turnEndedEarly: true } });
    mocks.gameState.pendingWindow = { ...windowOf(""), currentResponderId: responder };
    expect(actions().current!.myEffects).toBe(false);
    expect(asksPlayer({ currentResponderId: responder }, responder)).toBe(false);
  });

  it("a second press while the call is running does not end the next turn too", async () => {
    setTurn("red", { red: { tookActionThisTurn: true, actionsLeft: 0, turnEndedEarly: true } });
    let answer = () => {};
    mocks.endTurn.mockClear();
    mocks.endTurn.mockImplementationOnce(() => new Promise<void>((resolve) => { answer = resolve; }));
    const result = actions();
    act(() => result.current!.endTurn());
    expect(result.current!.can.endTurn).toBe(false);
    act(() => result.current!.endTurn());
    expect(mocks.endTurn).toHaveBeenCalledTimes(1);
    act(() => answer());
    await waitFor(() => expect(result.current!.can.endTurn).toBe(true));
    expect(result.current!.can.endTurn).toBe(true);
  });

  it("after a pass the expedition is named too", async () => {
    setTurn("red", { red: { passed: true, turnEndedEarly: true } });
    mocks.expeditions = { tradeGoods: { completedBy: null } };
    const result = actions();
    await waitFor(() => expect(result.current!.why.endTurn).toMatch(/^Hand over\. Until then an expedition/));
  });

  it("no slice is left: the expedition is neither offered nor named", () => {
    setTurn("red", { red: { tookActionThisTurn: true, actionsLeft: 0, turnEndedEarly: true } });
    mocks.expeditions = { tradeGoods: { completedBy: "blue" } };
    const { can, why } = actions().current!;
    expect(can).toMatchObject({ endTurn: true, expedition: false });
    expect(why.endTurn).toBe("Hand over to the next player");
  });

  it("a turn ended by force without an action does not say that I acted", () => {
    setTurn("red", { red: { tookActionThisTurn: false, actionsLeft: 0, turnEndedEarly: true } });
    expect(actions().current!.why.strategy).toBe("Your turn was ended - Finish turn");
  });

  it.each([
    [true, "Finish turn", "Hand over. Until then an expedition is possible, if you can pay for it"],
    [false, "End turn", "End your turn to hand over. Until then an expedition is possible, if you can pay for it"],
  ])("only the expedition left (turn ended: %s): %s names it", async (turnEndedEarly, label, why) => {
    setTurn("red", { red: { tookActionThisTurn: true, actionsLeft: 0, turnEndedEarly } });
    mocks.expeditions = { tradeGoods: { completedBy: null } };
    const result = actions();
    await waitFor(() => expect(result.current!.why.endTurn).toBe(why));
    expect(result.current!.endLabel).toBe(label);
    expect(result.current!.can).toMatchObject({ endTurn: true, expedition: true });
  });
});

it("Skip phase is silent on click: the new phase in the feed sounds (T-0894)", () => {
  mocks.hostTools = true;
  try {
    renderPanel();
    expect(soundForClick(screen.getByRole("button", { name: "Skip phase" }))).toBeNull();
    expect(soundForClick(screen.getByRole("button", { name: "Skip player" }))).toBe("click");
  } finally {
    mocks.hostTools = false;
  }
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

  it("asks for confirmation with words alone on both Pass buttons", () => {
    setTurn("red");
    renderPanel();
    fireEvent.click(passButton());
    expect(screen.getByRole("button", { name: "Yes, pass" }).querySelector("svg")).toBeNull();
    expect(passButton().querySelector("svg")).toBeNull();
  });

  it("also uses words alone for the agenda Pass", () => {
    mocks.gameState.phase = "agenda";
    renderPanel();
    expect(passButton().querySelector("svg")).toBeNull();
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
        currentResponderId: "p1",
        context: { event: "turn", moment: "end" },
      },
    };
    renderPanel();

    expect(screen.queryByRole("button", { name: /^(end|finish) turn$/i })).toBeNull();
    expect(screen.getByText("End of turn. Use or decline your effects.")).toBeInTheDocument();
  });

  it("forced end in the held state with window closed: Finish turn and Expedition work (T-0863)", async () => {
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

    expect(screen.getByRole("button", { name: "Finish turn" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: /^end turn$/i })).toBeNull();
    await waitFor(() => expect(screen.getByRole("button", { name: /^expedition$/i })).toBeEnabled());
    expect(screen.getByText("An expedition is still possible. Or press Finish turn.")).toBeInTheDocument();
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
