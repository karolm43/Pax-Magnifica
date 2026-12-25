/* T-0944: the shared game data covers the objective this screen is still turning over. */
import { act, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { GameContextProvider } from "./GameContextProvider";
import { useRevealScreen } from "./revealScreen";
import { useGameData } from "./useGameContext";

const objective = { key: "corner", name: "Corner the Market", pointValue: 1, revealed: true };
const doc = {
  gameState: { status: { log: [{ step: 2, label: "revealed", objective: "corner" }] } },
  objectives: { stage1Objectives: [objective], stage2Objectives: [], customObjectives: [], allObjectives: [objective] },
};
vi.mock("@/api/usePlayerData", () => ({
  useGameDocument: () => ({ data: doc, isLoading: false, isError: false, error: null, refetch: vi.fn() }),
}));
vi.mock("@/entities/game/buildGameContext", () => ({
  buildGameContext: (data: typeof doc) => ({ objectives: data.objectives, factionImageMap: {} }),
}));
vi.mock("@/entities/game/factionImageCache", () => ({ storeFactionImagesForGame: vi.fn() }));
vi.mock("@/state/useLiveMoveReplay", () => ({ useLiveMoveReplay: () => ({ replay: undefined, arriving: false, stop: vi.fn() }) }));
vi.mock("@/domains/map/useBoardTurns", () => ({ useBoardTurns: () => 0 }));
vi.mock("@/entities/replay/historicalMapTransitions", () => ({ buildMapReplayPlan: () => ({}), replayRunDuration: () => 0 }));

const Table = () => <p>{useGameData()?.objectives?.stage1Objectives.map((o) => o.name).join()}</p>;

afterEach(() => useRevealScreen.setState({ held: null }));

it("shows the name only once the card has turned on this screen", () => {
  useRevealScreen.setState({ held: { round: 2, late: false } });
  render(<GameContextProvider gameId="g"><Table /></GameContextProvider>);
  expect(screen.getByText("UNREVEALED")).toBeInTheDocument();
  act(() => useRevealScreen.setState({ held: null }));
  expect(screen.getByText("Corner the Market")).toBeInTheDocument();
});
