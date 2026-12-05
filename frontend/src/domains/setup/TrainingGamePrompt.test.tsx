import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TrainingGamePrompt } from "./TrainingGamePrompt";
import { useTrainingGameStore } from "./trainingGameStore";

const initial = useTrainingGameStore.getState();

beforeEach(() => {
  useTrainingGameStore.setState({ open: true, busy: false, error: null });
});

afterEach(() => {
  useTrainingGameStore.setState(
    { open: false, busy: false, error: null, confirm: initial.confirm, cancel: initial.cancel },
    false,
  );
});

describe("TrainingGamePrompt", () => {
  it("says what is replaced and that the running game stays in the saves", () => {
    render(<TrainingGamePrompt />);
    expect(screen.getByText("Start a training game?")).toBeInTheDocument();
    expect(screen.getByText(/A game is already running/)).toBeInTheDocument();
    expect(screen.getByText(/stays in your saves/)).toBeInTheDocument();
  });

  it("starts only with the second button", async () => {
    const user = userEvent.setup();
    const confirm = vi.fn();
    const cancel = vi.fn();
    useTrainingGameStore.setState({ confirm, cancel });
    render(<TrainingGamePrompt />);

    await user.click(screen.getByRole("button", { name: "Start training game" }));
    expect(confirm).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: "Keep the game" }));
    expect(cancel).toHaveBeenCalledTimes(1);
  });

  it("shows a server error inside the question", () => {
    useTrainingGameStore.setState({ error: "The backend is not running" });
    render(<TrainingGamePrompt />);
    expect(screen.getByRole("alert")).toHaveTextContent("The backend is not running");
  });
});
