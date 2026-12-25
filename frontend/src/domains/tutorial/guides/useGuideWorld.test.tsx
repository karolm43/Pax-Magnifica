import { act, renderHook, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { CART_ATTR } from "../domSignals";
import type { CoachContext } from "../coachHint";
import { useRevealScreen } from "@/state/revealScreen";
import { unitsOnBoard, trackProduction, useGuideWorld } from "./useGuideWorld";

/** The game and the coach as the production step of the viewer's own turn. */
const coach: CoachContext = {
  phase: "action",
  setupPending: false,
  winner: false,
  turnName: "Sol",
  myTurn: true,
  myId: "p1",
  turnIsBot: false,
  myCardPicked: true,
  myCardPlayed: false,
  passed: false,
  tookAction: false,
  activeSystem: "26",
  tacticalStep: "PRODUCTION",
  inCombat: false,
  windowOpen: false,
  myDecision: false,
  isSpeaker: false,
  canAdvancePhase: false,
  cargoShipHeld: false,
  statusStep: null,
  agendaStep: null,
  agendaVoter: false,
  agendaVoted: false,
  agendaPlanetVote: false,
};

let units = 3;
let gameState: Record<string, unknown>;
let gameData: Record<string, unknown>;
/** The exploration view the window query would return (shared with the world). */
let explorationView: Record<string, unknown> | null = null;
/** The Hold list the normal interface would show (its own query, shared with the world). */
let holdData: { steps: { stepsBack: number; cards: { card_id: string; name: string; window: string }[] }[] } | null = null;

const tiles = () => ({
  "26": {
    unitsByFaction: {
      sol: [{ entityType: "unit", entityId: "carrier", count: units }],
    },
    planets: {},
  },
});

vi.mock("../useCoachContext", () => ({ useCoachContext: () => coach }));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: gameState }) }));
vi.mock("@/api/useActionCard", () => ({
  useActionCardPlayability: () => ({ data: {} }),
  useHoldCandidates: () => ({ data: holdData }),
}));
vi.mock("@/api/useOffers", () => ({ useOffers: () => ({ data: [] }) }));
vi.mock("@/domains/exploration/useExploration", () => ({
  useExploration: () => ({ data: explorationView }),
}));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => gameData }));

const wrapper = ({ children }: { children: ReactNode }) => (
  <MemoryRouter>{children}</MemoryRouter>
);

/** The cart on screen: what the player asks for, not what the game already built. */
function cart(count: number) {
  document.querySelector(`[${CART_ATTR}]`)?.remove();
  if (count === 0) return;
  const node = document.createElement("div");
  node.setAttribute(CART_ATTR, String(count));
  document.body.appendChild(node);
}

beforeEach(() => {
  units = 3;
  gameState = { activeTurnPlayer: "blue", tacticalStep: "PRODUCTION" };
  gameData = {
    playerData: [
      {
        color: "blue",
        faction: "sol",
        controlType: "HUMAN",
        discordId: "p1",
        acCount: 0,
        tacticalCC: 2,
        tookActionThisTurn: false,
        passed: false,
      },
    ],
    tiles: tiles(),
  };
  cart(0);
});

describe("unitsOnBoard", () => {
  it("counts the faction's units in space and on planets", () => {
    const board = {
      "26": {
        unitsByFaction: { sol: [{ entityType: "unit", count: 2 }], p2: [{ entityType: "unit", count: 4 }] },
        planets: {
          atlas: { unitsByFaction: { sol: [{ entityType: "unit", count: 1 }] } },
        },
      },
    };
    expect(unitsOnBoard(board, "sol")).toBe(3);
    expect(unitsOnBoard(board, "p2")).toBe(4);
    expect(unitsOnBoard(board, "nobody")).toBe(0);
  });
});

describe("trackProduction", () => {
  it("judges the build on the board, never on the cart", () => {
    expect(trackProduction({ units: null, built: false }, false, 3)).toEqual({
      units: null,
      built: false,
    });
    const start = trackProduction({ units: null, built: false }, true, 3);
    expect(start).toEqual({ units: 3, built: false });
    // The same board: the last unit taken out of the cart builds nothing.
    expect(trackProduction(start, true, 3)).toEqual({ units: 3, built: false });
    // A unit on the board: built, and it stays built.
    const built = trackProduction(start, true, 4);
    expect(built.built).toBe(true);
    expect(trackProduction(built, true, 4).built).toBe(true);
    // Out of the step the latch goes.
    expect(trackProduction(built, false, 4)).toEqual({ units: null, built: false });
  });
});

describe("useGuideWorld - the wiring of the phase guides", () => {
  const agenda = (patch: Record<string, unknown>) => ({
    step: "VOTE",
    agendaNumber: 1,
    totalAgendas: 2,
    speakerId: "p2",
    currentVoter: "p1",
    voteOrder: ["p1", "p2"],
    votes: {},
    abstained: [],
    blocked: [],
    kind: "for_against",
    outcomes: ["for", "against"],
    voters: {
      p1: {
        planets: [{ planet: "jord", influence: 4, exhausted: false }, { planet: "lisis", influence: 2, exhausted: true }],
        available: 4,
        total: 6,
        extra: 0,
        predictive: { owned: false, ready: false, votes: 0 },
      },
    },
    lawsInPlay: {},
    ...patch,
  });
  const player = (patch: Record<string, unknown>) => ({
    color: "blue",
    faction: "sol",
    controlType: "HUMAN",
    discordId: "p1",
    acCount: 0,
    tacticalCC: 2,
    tookActionThisTurn: false,
    passed: false,
    transactedWith: [],
    ...patch,
  });
  const withDom = (attributes: Record<string, string>) => {
    for (const [name, value] of Object.entries(attributes)) {
      const node = document.createElement("div");
      node.setAttribute(name, value);
      document.body.appendChild(node);
    }
  };
  beforeEach(() => {
    document.body.querySelectorAll("[data-tour-outcome], [data-tour-picked], [data-tour-given], [data-tutorial-id]").forEach((n) => n.remove());
    holdData = null;
    explorationView = null;
  });

  it("stays with the open objective until this screen closes it (T-0944)", async () => {
    gameState = {
      activeTurnPlayer: "blue",
      status: { step: "REDISTRIBUTE", scoredPublic: [], scoredSecret: [], done: [], publicOptions: {}, secretOptions: {} },
    };
    useRevealScreen.setState({ cardOpen: true });
    const { result } = renderHook(() => useGuideWorld(), { wrapper });
    expect(result.current.statusStep).toBe("READ_OBJECTIVE");
    act(() => useRevealScreen.setState({ cardOpen: false }));
    await waitFor(() => expect(result.current.statusStep).toBe("REDISTRIBUTE"));
  });

  it("reads the status steps and what the viewer can do in them", async () => {
    gameState = {
      activeTurnPlayer: "blue",
      status: {
        step: "SCORE_OBJECTIVES",
        scoredPublic: ["p1"],
        scoredSecret: [],
        done: [],
        publicOptions: { p1: [{ key: "sway", ready: true, threshold: 8, progress: 9 }] },
        secretOptions: { p1: [{ key: "defy", ready: false, threshold: 1, progress: 0 }] },
        plotOptions: {},
        unassignedCc: {},
        fleetExcess: {},
      },
    };
    const { result } = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(result.current.statusStep).toBe("SCORE_OBJECTIVES"));
    expect(result.current.statusScored).toBe(true); // a public objective was already scored
    expect(result.current.statusScoreable).toBe(false); // the ready one is public, already scored
    // A secret ready while nothing was scored yet: scoreable.
    gameState = {
      ...gameState,
      status: {
        ...(gameState.status as Record<string, unknown>),
        scoredPublic: [],
        secretOptions: { p1: [{ key: "defy", ready: true, threshold: 1, progress: 1 }] },
      },
    };
    const second = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(second.result.current.statusScoreable).toBe(true));
    expect(second.result.current.statusScored).toBe(false);

    // The token step is done when the server lists the viewer in `done`.
    gameState = {
      ...gameState,
      status: { ...(gameState.status as Record<string, unknown>), step: "REDISTRIBUTE", done: ["p1"] },
    };
    const third = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(third.result.current.statusTokensDone).toBe(true));
  });

  it("reads the agenda voter, the chosen outcome and the planet vote", async () => {
    gameState = { activeTurnPlayer: "blue", agendaPhase: agenda({}) };
    const { result } = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(result.current.agendaStep).toBe("VOTE"));
    expect(result.current.agendaVoter).toBe(true);
    expect(result.current.agendaVoted).toBe(false);
    expect(result.current.agendaVotePlanets).toBe(1); // one planet is exhausted
    expect(result.current.agendaPlanetVote).toBe(false);

    act(() => withDom({ "data-tour-outcome": "for", "data-tour-picked": "1" }));
    await waitFor(() => expect(result.current.agendaOutcomeChosen).toBe(true));
    expect(result.current.agendaPlanetsPicked).toBe(1);

    // The vote is in, and the agenda elects a planet: chosen on the board.
    gameState = {
      activeTurnPlayer: "blue",
      agendaPhase: agenda({
        kind: "planet",
        outcomes: ["jord", "lisis"],
        votes: { p1: { outcome: "jord", votes: 4, planets: ["jord"] } },
      }),
    };
    const second = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(second.result.current.agendaVoted).toBe(true));
    expect(second.result.current.agendaPlanetVote).toBe(true);
    expect(second.result.current.agendaPickPlanets).toEqual(["jord", "lisis"]);
  });

  it("reads the trade table, by colour, and the hold list", async () => {
    gameData = {
      playerData: [player({ color: "blue" }), player({ color: "green", discordId: "p2", faction: "jolnar" })],
      tiles: tiles(),
    };
    gameState = {
      activeTurnPlayer: "blue",
      transactionTables: [{ opener: "p1", partner: "p2", ready: ["p1"], prefilled: false, stamp: 1 }],
    };
    act(() => withDom({ "data-tour-given": "1" }));
    const { result } = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(result.current.transactionPartner).toBe("p2"));
    expect(result.current.transactionGiven).toBe(true);
    expect(result.current.transactionReady).toBe(true);

    // `transactedWith` is by colour: the table with that partner is over.
    gameData = {
      ...gameData,
      playerData: [player({ transactedWith: ["green"] }), player({ color: "green", discordId: "p2", faction: "jolnar" })],
    };
    const second = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(second.result.current.transactionPartner).toBeNull());

    // Hold: only cards that lie at least one step back count.
    holdData = {
      steps: [
        { stepsBack: 0, cards: [{ card_id: "now", name: "Now", window: "Action" }] },
        { stepsBack: 2, cards: [{ card_id: "missed", name: "Missed", window: "Action" }] },
      ],
    };
    const third = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(third.result.current.holdCards).toBe(1));
  });

  it("asks for a reaction guide only when the window waits for the viewer", async () => {
    gameState = {
      activeTurnPlayer: "blue",
      reactionPause: { key: "agenda", label: "After an agenda", eligible: ["p2"], passed: [] },
    };
    const { result } = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(result.current.phase).toBe("action"));
    expect(result.current.reactionWindow).toBe(false);

    gameState = {
      activeTurnPlayer: "blue",
      reactionPause: { key: "agenda", label: "After an agenda", eligible: ["p1"], passed: [] },
    };
    const second = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(second.result.current.reactionWindow).toBe(true));

    // Already passed: the banner asks someone else (or nobody) now.
    gameState = {
      activeTurnPlayer: "blue",
      reactionPause: { key: "agenda", label: "After an agenda", eligible: ["p1"], passed: ["p1"] },
    };
    const third = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(third.result.current.reactionWindow).toBe(false));
  });

  it("ends the exploration guide when no planet or frontier token waits", async () => {
    gameState = {
      activeTurnPlayer: "blue",
      activeExploration: { system: "000" },
      productionGrant: null,
    };
    explorationView = {
      active: true,
      player: "sol",
      queue: [{ planet: "tiamat", traits: ["cultural"] }],
      current: null,
      log: [],
      frontierPending: 0,
      done: false,
    };
    const { result, rerender } = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(result.current.exploring).toBe(true));

    // A frontier token waiting on the map keeps the guide up.
    explorationView = { ...explorationView, queue: [], frontierPending: 1 };
    rerender();
    await waitFor(() => expect(result.current.exploring).toBe(true));

    // Only the Done click remains: the guide ends without a Done tip.
    explorationView = {
      active: true,
      player: "sol",
      queue: [],
      current: null,
      log: [{ planet: "tiamat", deck: "cultural", summary: "", fate: "discarded" }],
      frontierPending: 0,
      done: true,
    };
    rerender();
    await waitFor(() => expect(result.current.exploring).toBe(false));
  });

  it("shows the exploration guide only for the viewer's own exploration", async () => {
    gameData = {
      playerData: [
        player({ color: "blue" }),
        player({ color: "green", discordId: "p2", faction: "jolnar" }),
        player({ color: "red", discordId: "p3", faction: "hacan", controlType: "BOT" }),
      ],
      tiles: tiles(),
    };
    gameState = { activeTurnPlayer: "blue", activeExploration: { system: "000" } };
    const view = (explorer: string) => ({
      active: true,
      player: explorer,
      queue: [{ planet: "tiamat", traits: ["cultural"] }],
      current: null,
      log: [],
      frontierPending: 0,
      done: false,
    });

    explorationView = view("sol");
    const { result, rerender } = renderHook(() => useGuideWorld(), { wrapper });
    await waitFor(() => expect(result.current.exploring).toBe(true));

    // Another player's exploration during the viewer's turn is not the viewer's moment.
    explorationView = view("jolnar");
    rerender();
    await waitFor(() => expect(result.current.exploring).toBe(false));

    // A bot's exploration during the viewer's turn is not the viewer's moment either.
    explorationView = view("hacan");
    rerender();
    await waitFor(() => expect(result.current.exploring).toBe(false));

    // A view that is not loaded or whose request failed is not "exploring".
    explorationView = null;
    rerender();
    await waitFor(() => expect(result.current.exploring).toBe(false));
  });
});

describe("useGuideWorld - production built", () => {
  it("no tick when the cart is emptied by hand, a tick when the game built the units", async () => {
    const { result, rerender } = renderHook(() => useGuideWorld(), { wrapper });

    act(() => cart(3));
    await waitFor(() => expect(result.current.productionCart).toBe(3));
    expect(result.current.productionBuilt).toBe(false);

    // Clear: the order goes, the board does not change.
    act(() => cart(0));
    await waitFor(() => expect(result.current.productionCart).toBe(0));
    expect(result.current.productionBuilt).toBe(false);

    // Produce: the unit stands on the board in the game document.
    units = 4;
    gameData = { ...gameData, tiles: tiles() };
    rerender();
    await waitFor(() => expect(result.current.productionBuilt).toBe(true));
  });
});
