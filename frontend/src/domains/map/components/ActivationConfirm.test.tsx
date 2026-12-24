import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { ActivationConfirm } from "./ActivationConfirm";

const mocks = vi.hoisted(() => ({
  gameState: {} as Record<string, unknown>,
  gameData: {} as Record<string, unknown>,
  player: {} as Record<string, unknown>,
  activateSystem: vi.fn<(position: string) => Promise<void>>(),
}));

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.gameState }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => mocks.gameData,
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => mocks.player,
}));

/** Mirrors a caller: asks, then activates only when the bubble resolves true. */
function Harness({ gameId = "g1" }: { gameId?: string }) {
  return (
    <>
      <ActivationConfirm gameId={gameId} />
      <button
        type="button"
        onClick={() =>
          void useAppStore
            .getState()
            .askActivation("NE3c", { x: 40, y: 50 })
            .then((ok) => {
              if (ok) void mocks.activateSystem("NE3c");
            })
        }
      >
        ask
      </button>
      <button
        type="button"
        onClick={() =>
          void useAppStore
            .getState()
            .askActivation("NE3c", { x: 40, y: 50 }, { warfare: true })
            .then((ok) => {
              if (ok) void mocks.activateSystem("NE3c");
            })
        }
      >
        ask warfare
      </button>
    </>
  );
}

const ask = () => fireEvent.click(screen.getByRole("button", { name: "ask" }));
const askWarfare = () =>
  fireEvent.click(screen.getByRole("button", { name: "ask warfare" }));
const dialog = () => screen.queryByRole("dialog", { name: "Activate system" });
const flush = () => act(async () => { await Promise.resolve(); });

describe("ActivationConfirm", () => {
  beforeEach(() => {
    mocks.gameState = { phase: "action", activeTurnPlayer: "red", activeSystem: null };
    mocks.player = { faction: "sol", color: "red", active: true, passed: false, tacticalCC: 3 };
    mocks.gameData = {
      playerData: [
        { faction: "sol", color: "red", active: true, passed: false, tacticalCC: 3 },
      ],
      tiles: {
        NE3c: { position: "NE3c", systemId: "23", commandCounters: [] },
      },
    };
    mocks.activateSystem.mockResolvedValue(undefined);
    useAppStore.setState({ activationAsk: null, activateMode: false, activateRequest: null });
  });
  afterEach(() => {
    act(() => useAppStore.getState().answerActivation(false));
    useAppStore.setState({ activationAsk: null, systemDossier: null });
    vi.clearAllMocks();
  });

  it("shows the system name and what activating costs; no third button (Escape or a press outside closes it)", () => {
    render(<Harness />);
    ask();
    const box = dialog();
    expect(box).not.toBeNull();
    expect(box).toHaveAttribute("data-side", "below");
    expect(box).toHaveTextContent("Saudor (NE3c)");
    expect(within(box!).getByRole("img", { name: "Costs 1 tactic token: 3 to 2" })).toHaveTextContent("3 to 2");
    const buttons = within(box!).getAllByRole("button");
    expect(buttons).toHaveLength(2);
    expect(buttons[0]).toHaveAccessibleName("Activate");
    // Silent on click (the activation event answers it); hover tick kept via its primary plate.
    expect(buttons[0]).toHaveAttribute("data-sound", "none");
    expect(buttons[1]).toHaveAccessibleName("More info");
  });

  it("points down at a hex near the lower viewport edge", () => {
    render(<Harness />);
    act(() => {
      void useAppStore.getState().askActivation("NE3c", { x: 200, y: window.innerHeight - 4 });
    });
    expect(dialog()).toHaveAttribute("data-side", "above");
  });

  it("Activate resolves true and activates once", async () => {
    render(<Harness />);
    ask();
    fireEvent.click(screen.getByRole("button", { name: "Activate" }));
    await flush();
    expect(mocks.activateSystem).toHaveBeenCalledExactlyOnceWith("NE3c");
    expect(dialog()).toBeNull();
  });

  it("Enter resolves true", async () => {
    render(<Harness />);
    ask();
    fireEvent.keyDown(window, { key: "Enter" });
    await flush();
    expect(mocks.activateSystem).toHaveBeenCalledExactlyOnceWith("NE3c");
    expect(dialog()).toBeNull();
  });

  it.each([
    ["Esc", () => fireEvent.keyDown(window, { key: "Escape" })],
    ["outside click", () => fireEvent.pointerDown(document.body)],
  ])("%s resolves false and never activates", async (_how, dismiss) => {
    render(<Harness />);
    ask();
    expect(dialog()).not.toBeNull();
    dismiss();
    await flush();
    expect(dialog()).toBeNull();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });

  it("More info closes the ask and opens the dossier", async () => {
    render(<Harness />);
    ask();
    fireEvent.click(screen.getByRole("button", { name: "More info" }));
    await flush();
    expect(dialog()).toBeNull();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
    expect(useAppStore.getState().systemDossier).toEqual({
      position: "NE3c",
      systemId: "23",
    });
  });

  it("shows the Il Na Viroset text when activating again with my own token", () => {
    mocks.player = {
      faction: "sol",
      color: "red",
      active: true,
      passed: false,
      tacticalCC: 3,
      canActivateOwnTokens: true,
    };
    mocks.gameData = {
      playerData: [
        {
          faction: "sol",
          color: "red",
          active: true,
          passed: false,
          tacticalCC: 3,
          canActivateOwnTokens: true,
        },
      ],
      tiles: {
        NE3c: { position: "NE3c", systemId: "23", commandCounters: ["sol"] },
      },
    };
    render(<Harness />);
    ask();
    expect(dialog()).toHaveTextContent("Il Na Viroset: both tokens return, your turn ends");
    expect(screen.queryByRole("img", { name: /Costs 1 tactic token/ })).toBeNull();
  });

  it("a new ask replaces the bubble and resolves the previous one false", async () => {
    render(<Harness />);
    let first!: Promise<boolean>;
    let second!: Promise<boolean>;
    act(() => {
      first = useAppStore.getState().askActivation("NE3c", { x: 40, y: 50 });
    });
    act(() => {
      second = useAppStore.getState().askActivation("NE3c", { x: 10, y: 10 });
    });
    await expect(first).resolves.toBe(false);
    expect(dialog()).not.toBeNull();
    act(() => useAppStore.getState().answerActivation(false));
    await expect(second).resolves.toBe(false);
  });

  it("pickActivateTile carries the click point into activateRequest", () => {
    act(() => useAppStore.getState().toggleActivateMode());
    act(() => useAppStore.getState().pickActivateTile("NE3c", { x: 12, y: 34 }));
    expect(useAppStore.getState().activateRequest).toEqual({
      position: "NE3c",
      x: 12,
      y: 34,
    });
    act(() => useAppStore.getState().clearActivateRequest());
    act(() => useAppStore.getState().toggleActivateMode());
  });

  it("closes on wheel zoom without activating", async () => {
    render(<Harness />);
    ask();
    expect(dialog()).not.toBeNull();
    fireEvent.wheel(window, { deltaY: -120, ctrlKey: true });
    await flush();
    expect(dialog()).toBeNull();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });

  it("moves focus to Activate and restores it on close", async () => {
    render(<Harness />);
    const trigger = screen.getByRole("button", { name: "ask" });
    trigger.focus();
    ask();
    expect(screen.getByRole("button", { name: "Activate" })).toHaveFocus();
    fireEvent.keyDown(window, { key: "Escape" });
    await flush();
    expect(trigger).toHaveFocus();
  });

  it("a game switch clears the pending ask and a stale confirm never posts", async () => {
    const { rerender } = render(<Harness gameId="g1" />);
    let pending!: Promise<boolean>;
    act(() => {
      pending = useAppStore.getState().askActivation("NE3c", { x: 40, y: 50 });
    });
    expect(dialog()).not.toBeNull();
    rerender(<Harness gameId="g2" />);
    await expect(pending).resolves.toBe(false);
    expect(dialog()).toBeNull();
    expect(useAppStore.getState().activationAsk).toBeNull();
    act(() => useAppStore.getState().answerActivation(true));
    await flush();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });

  it("unmounting the game view clears the pending ask and never posts", async () => {
    const { unmount } = render(<Harness />);
    let pending!: Promise<boolean>;
    act(() => {
      pending = useAppStore.getState().askActivation("NE3c", { x: 40, y: 50 });
    });
    expect(dialog()).not.toBeNull();
    unmount();
    await expect(pending).resolves.toBe(false);
    expect(useAppStore.getState().activationAsk).toBeNull();
    act(() => useAppStore.getState().answerActivation(true));
    await flush();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });

  it("Warfare variant: Warfare wording, Activate submits, Escape does not (T-0862)", async () => {
    render(<Harness />);
    askWarfare();
    const box = dialog();
    expect(box).not.toBeNull();
    expect(box).toHaveTextContent("Saudor (NE3c)");
    expect(box).toHaveTextContent("Warfare: no token placed");
    expect(within(box!).queryByRole("img", { name: /Costs 1 tactic token/ })).toBeNull();
    fireEvent.keyDown(window, { key: "Escape" });
    await flush();
    expect(dialog()).toBeNull();
    expect(mocks.activateSystem).not.toHaveBeenCalled();

    askWarfare();
    expect(dialog()).not.toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Activate" }));
    await flush();
    expect(mocks.activateSystem).toHaveBeenCalledExactlyOnceWith("NE3c");
    expect(dialog()).toBeNull();
  });

  it("Warfare variant stays open when the normal legality gate would close it", async () => {
    render(<Harness />);
    askWarfare();
    expect(dialog()).not.toBeNull();
    // Same state move that closes a normal ask (the system became the active one):
    // a Warfare ask is exempt from the normal activation legality gate.
    mocks.gameState = { phase: "action", activeTurnPlayer: "red", activeSystem: "NE3c" };
    act(() =>
      useAppStore.setState({
        activationAsk: { position: "NE3c", x: 40, y: 50, warfare: true },
      }),
    );
    await flush();
    expect(dialog()).not.toBeNull();
    expect(dialog()).toHaveTextContent("Warfare: no token placed");
  });

  it("closes itself when the target stops being legal", async () => {
    render(<Harness />);
    ask();
    expect(dialog()).not.toBeNull();
    mocks.gameState = { phase: "action", activeTurnPlayer: "red", activeSystem: "NE3c" };
    // A fresh render with the new state (the bubble re-renders) closes the ask.
    act(() => useAppStore.setState({ activationAsk: { position: "NE3c", x: 40, y: 50 } }));
    await flush();
    expect(dialog()).toBeNull();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });
});
