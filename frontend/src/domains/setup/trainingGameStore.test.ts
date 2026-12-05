/**
 * The question before a training game replaces a running one (T-0047 step 5): any game,
 * a solo game included, is replaced only after it is accepted.
 */
import { beforeEach, describe, expect, it, vi } from "vitest";
import { hasRunningGame, startTrainingGame } from "./trainingGame";
import { useTrainingGameStore } from "./trainingGameStore";

vi.mock("./trainingGame", () => ({
  hasRunningGame: vi.fn(),
  startTrainingGame: vi.fn(),
}));

const runs = vi.mocked(hasRunningGame);
const start = vi.mocked(startTrainingGame);

beforeEach(() => {
  runs.mockReset();
  start.mockReset();
  useTrainingGameStore.setState({ open: false, busy: false, error: null });
});

describe("useTrainingGameStore", () => {
  it("asks first when a game is running, a solo one included", async () => {
    runs.mockResolvedValue(true);

    await useTrainingGameStore.getState().request();

    expect(runs).toHaveBeenCalledTimes(1);
    expect(start).not.toHaveBeenCalled();
    expect(useTrainingGameStore.getState()).toMatchObject({ open: true, busy: false });
  });

  it("starts at once when no game is running", async () => {
    runs.mockResolvedValue(false);
    start.mockResolvedValue(undefined);

    await useTrainingGameStore.getState().request();

    expect(start).toHaveBeenCalledTimes(1);
    expect(useTrainingGameStore.getState().open).toBe(false);
  });

  it("starts the game only after the question was accepted", async () => {
    runs.mockResolvedValue(true);
    await useTrainingGameStore.getState().request();
    start.mockResolvedValue(undefined);

    await useTrainingGameStore.getState().confirm();

    expect(start).toHaveBeenCalledTimes(1);
    expect(useTrainingGameStore.getState()).toMatchObject({ open: false, busy: false });
  });

  it("keeps the running game when the question is declined", async () => {
    runs.mockResolvedValue(true);
    await useTrainingGameStore.getState().request();

    useTrainingGameStore.getState().cancel();

    expect(start).not.toHaveBeenCalled();
    expect(useTrainingGameStore.getState()).toMatchObject({ open: false, error: null });
  });

  it("shows the server's error in the question", async () => {
    runs.mockResolvedValue(false);
    start.mockRejectedValue(new Error("The backend is not running"));

    await useTrainingGameStore.getState().request();

    expect(useTrainingGameStore.getState()).toMatchObject({
      open: true,
      busy: false,
      error: "The backend is not running",
    });
  });

  it("does not ask again while the request is in flight", async () => {
    runs.mockResolvedValue(true);
    const first = useTrainingGameStore.getState().request();
    await useTrainingGameStore.getState().request();
    await first;
    expect(runs).toHaveBeenCalledTimes(1);
  });
});
