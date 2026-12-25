/*
 * PT-19 (T-0488, attempt 2): useCoachContext must carry the real end reason into the coach
 * hint, so a game ended by the round limit / running out of objectives does not tell the
 * player "someone reached the victory point goal". Rendered through CoachSection (the real
 * useCoachContext hook, only its data hooks mocked) and asserted by visible text.
 */
import { act, cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { CoachSection } from "./CoachSection";
import { useTutorialStore } from "./tutorialStore";
import { useRevealScreen } from "@/state/revealScreen";

const mocks = vi.hoisted(() => ({
  gameState: null as unknown,
  gameData: null as unknown,
}));

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.gameState }),
}));

vi.mock("@/api/useBoardEditor", () => ({
  useStrategyCards: () => ({ data: [] }),
}));

vi.mock("@/state/useGameContext", () => ({
  useGameData: () => mocks.gameData,
}));

vi.mock("@/domains/network/useNetworkMe", () => ({
  useNetworkMe: () => ({ data: undefined }),
  useCanActAs: () => () => true,
}));

vi.mock("@/domains/map/unitHandStore", () => ({
  useUnitHand: (sel: (s: { hand: null }) => unknown) => sel({ hand: null }),
}));

vi.mock("@/domains/agenda/AgendaMapPick", () => ({
  isPlanetAgenda: (kind: string) => kind.startsWith("planet") && kind !== "planet_trait",
}));

function finishedGame(endReason: string) {
  mocks.gameState = {
    phase: "finished",
    winnerId: "p1",
    endReason,
    maxRounds: 10,
    activeTurnPlayer: "red",
    activeSystem: null,
    tacticalStep: null,
    activeCombat: null,
    pendingWindow: null,
    status: null,
    agendaPhase: null,
    setup: null,
    speaker: "red",
    canAdvancePhase: false,
  };
  mocks.gameData = {
    playerData: [
      { discordId: "p1", faction: "letnev", color: "red", controlType: "HUMAN" },
    ],
    vpsToWin: 10,
    gameRound: 9,
  };
}

function heldEndWindowGame() {
  mocks.gameState = {
    phase: "action",
    winnerId: null,
    endReason: null,
    maxRounds: 10,
    activeTurnPlayer: "red",
    activeSystem: null,
    tacticalStep: null,
    activeCombat: null,
    pendingWindow: {
      windowType: "REACTION",
      context: { event: "turn", moment: "end" },
      isComplete: false,
      currentResponderId: "p2",
    },
    status: null,
    agendaPhase: null,
    setup: null,
    speaker: "red",
    canAdvancePhase: false,
  };
  mocks.gameData = {
    playerData: [
      {
        discordId: "p1",
        faction: "letnev",
        color: "red",
        displayName: "The Barony of Letnev",
        controlType: "HUMAN",
        passed: false,
        tookActionThisTurn: true,
      },
    ],
    vpsToWin: 10,
    gameRound: 2,
  };
}

function renderCoach() {
  return render(
    <MemoryRouter>
      <CoachSection />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  act(() => useTutorialStore.setState({ coachOpen: true, pulseTarget: null }));
});

afterEach(() => {
  cleanup();
  act(() => useTutorialStore.setState({ coachOpen: false, pulseTarget: null }));
});

describe("useCoachContext end reason reaches the coach hint (PT-19)", () => {
  it("no_objectives: the hint says no public objectives remain", () => {
    finishedGame("no_objectives");
    renderCoach();
    expect(screen.getByText("The game is over")).toBeInTheDocument();
    expect(
      screen.getByText(/No public objectives remain\. The highest score takes the throne\./),
    ).toBeInTheDocument();
    expect(screen.queryByText(/victory point goal/)).toBeNull();
  });

  it("round_limit: the hint names the finished round from maxRounds, not the VP goal", () => {
    finishedGame("round_limit");
    renderCoach();
    // maxRounds is 10 while the current round counter is 9: the limit must win.
    expect(screen.getByText(/Round 10 has ended\. The highest score takes the throne\./)).toBeInTheDocument();
    expect(screen.queryByText(/victory point goal/)).toBeNull();
    expect(screen.queryByText(/Reached 10 victory points/)).toBeNull();
  });

  it("victory_points: the hint names the VP goal and the round it was reached in", () => {
    finishedGame("victory_points");
    renderCoach();
    expect(screen.getByText(/Reached 10 victory points in round 9\./)).toBeInTheDocument();
  });

  it("held end-of-turn window: the coach hint talks about its options, not End turn", () => {
    heldEndWindowGame();
    renderCoach();
    expect(screen.getByText("End of turn")).toBeInTheDocument();
    expect(screen.getByText(/end-of-turn effects|Use or decline each effect/)).toBeInTheDocument();
    expect(screen.queryByText(/Press End turn/)).toBeNull();
  });

  it("held end-of-turn window with nobody known asked: it does not tell me to decide", () => {
    heldEndWindowGame();
    (mocks.gameState as { pendingWindow: object }).pendingWindow = {
      windowType: "REACTION", context: { event: "turn", moment: "end" }, isComplete: false, currentResponderId: null,
    };
    renderCoach();
    expect(screen.getByText("Players are using or declining their end-of-turn effects.")).toBeInTheDocument();
  });
});

describe("useCoachContext follows the open objective of this screen (T-0944)", () => {
  afterEach(() => act(() => useRevealScreen.setState({ cardOpen: false })));

  it.each([
    ["status.scoring", { step: "REDISTRIBUTE" }, "Status phase: command tokens"],
    ["strategy", null, null], // the table has moved on, the card is still open here
  ])("in %s it says Continue first, then the step of the table", (phase, status, after) => {
    heldEndWindowGame();
    mocks.gameState = { ...(mocks.gameState as object), phase, status, pendingWindow: null, canAdvancePhase: true };
    act(() => useRevealScreen.setState({ cardOpen: true }));
    renderCoach();
    expect(screen.getByText(/then press Continue/)).toBeInTheDocument();
    mocks.gameState = { ...(mocks.gameState as object), canAdvancePhase: false };
    act(() => useRevealScreen.setState({ cardOpen: false }));
    expect(screen.queryByText(/then press Continue/)).toBeNull();
    if (after) expect(screen.getByText(after)).toBeInTheDocument();
  });
});
