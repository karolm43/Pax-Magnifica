import { StrictMode } from "react";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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

/** Mirrors a caller: asks, then activates only when the menu resolves true. */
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
const menu = () => screen.queryByRole("menu", { name: "Activate system" });
const item = (name: string | RegExp) => within(menu()!).getByRole("menuitem", { name });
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

  it("shows the system name and the menu rows Activate system / System details (menu looks like the context menu)", () => {
    render(<Harness />);
    ask();
    const box = menu();
    expect(box).not.toBeNull();
    expect(box).toHaveTextContent("Saudor (NE3c)");
    const buttons = within(box!).getAllByRole("menuitem");
    expect(buttons).toHaveLength(2);
    expect(buttons[0]).toHaveAccessibleName("Activate system");
    expect(buttons[1]).toHaveAccessibleName("System details");
    expect(within(box!).queryByRole("img", { name: /Costs 1 tactic token/ })).toBeNull();
  });

  it("clamps the menu with its real size under the top bar and inside the window on the right and bottom", () => {
    const rect = {
      x: 0,
      y: 0,
      top: 0,
      left: 0,
      right: 200,
      bottom: 120,
      width: 200,
      height: 120,
      toJSON: () => ({}),
    } as DOMRect;
    const spy = vi
      .spyOn(HTMLElement.prototype, "getBoundingClientRect")
      .mockReturnValue(rect);
    try {
      render(<Harness />);
      act(() => {
        void useAppStore
          .getState()
          .askActivation("NE3c", { x: window.innerWidth, y: window.innerHeight });
      });
      let box = menu()!;
      expect(parseFloat(box.style.left)).toBe(window.innerWidth - 200 - 8);
      expect(box.style.top).toContain(`${window.innerHeight - 120 - 8}px`);

      act(() => {
        void useAppStore.getState().askActivation("NE3c", { x: 40, y: 0 });
      });
      box = menu()!;
      expect(box.style.top).toBe(
        "max(calc(var(--map-viewport-top, 0px) + 8px), 8px)",
      );
    } finally {
      spy.mockRestore();
    }
  });

  it("Activate system resolves true and activates once", async () => {
    render(<Harness />);
    ask();
    fireEvent.click(item("Activate system"));
    await flush();
    expect(mocks.activateSystem).toHaveBeenCalledExactlyOnceWith("NE3c");
    expect(menu()).toBeNull();
  });

  it("Enter sent to the focused menuitem resolves true", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    ask();
    const row = item("Activate system");
    expect(row).toHaveFocus();
    await user.keyboard("{Enter}");
    await flush();
    expect(mocks.activateSystem).toHaveBeenCalledExactlyOnceWith("NE3c");
    expect(menu()).toBeNull();
  });

  it.each([
    ["Esc", () => fireEvent.keyDown(window, { key: "Escape" })],
    ["outside click", () => fireEvent.pointerDown(document.body)],
  ])("%s resolves false and never activates", async (_how, dismiss) => {
    render(<Harness />);
    ask();
    expect(menu()).not.toBeNull();
    dismiss();
    await flush();
    expect(menu()).toBeNull();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });

  it("System details closes the ask and opens the dossier", async () => {
    render(<Harness />);
    ask();
    fireEvent.click(item("System details"));
    await flush();
    expect(menu()).toBeNull();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
    expect(useAppStore.getState().systemDossier).toEqual({
      position: "NE3c",
      systemId: "23",
    });
  });

  it("shows the Il Na Viroset text when activating again with my own token", async () => {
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
    expect(menu()).toHaveTextContent("Il Na Viroset: both tokens return, your turn ends");
    expect(
      within(menu()!).getByRole("menuitem", {
        name: "Activate again (Il Na Viroset: both tokens return, your turn ends)",
      }),
    ).toBeVisible();
    expect(screen.queryByRole("img", { name: /Costs 1 tactic token/ })).toBeNull();
    fireEvent.click(item(/^Activate again/));
    await flush();
    expect(mocks.activateSystem).toHaveBeenCalledExactlyOnceWith("NE3c");
  });

  it("a new ask replaces the menu and resolves the previous one false", async () => {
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
    expect(menu()).not.toBeNull();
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
    expect(menu()).not.toBeNull();
    fireEvent.wheel(window, { deltaY: -120, ctrlKey: true });
    await flush();
    expect(menu()).toBeNull();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });

  it("moves focus to Activate system and restores it on close", async () => {
    render(<Harness />);
    const trigger = screen.getByRole("button", { name: "ask" });
    trigger.focus();
    ask();
    expect(item("Activate system")).toHaveFocus();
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
    expect(menu()).not.toBeNull();
    rerender(<Harness gameId="g2" />);
    await expect(pending).resolves.toBe(false);
    expect(menu()).toBeNull();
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
    expect(menu()).not.toBeNull();
    unmount();
    await expect(pending).resolves.toBe(false);
    expect(useAppStore.getState().activationAsk).toBeNull();
    act(() => useAppStore.getState().answerActivation(true));
    await flush();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });

  it("StrictMode double mount clears a pre-mount ask and keeps a new one", async () => {
    let previous!: Promise<boolean>;
    act(() => {
      previous = useAppStore.getState().askActivation("NE3c", { x: 40, y: 50 });
    });
    render(
      <StrictMode>
        <Harness />
      </StrictMode>,
    );
    await expect(previous).resolves.toBe(false);
    expect(useAppStore.getState().activationAsk).toBeNull();
    expect(menu()).toBeNull();

    ask();
    expect(menu()).not.toBeNull();
  });

  it("Warfare variant: Warfare wording, Activate submits, Escape does not (T-0862)", async () => {
    render(<Harness />);
    askWarfare();
    const box = menu();
    expect(box).not.toBeNull();
    expect(box).toHaveTextContent("Saudor (NE3c)");
    expect(box).toHaveTextContent("Warfare: no token placed");
    expect(within(box!).queryByRole("img", { name: /Costs 1 tactic token/ })).toBeNull();
    fireEvent.keyDown(window, { key: "Escape" });
    await flush();
    expect(menu()).toBeNull();
    expect(mocks.activateSystem).not.toHaveBeenCalled();

    askWarfare();
    expect(menu()).not.toBeNull();
    fireEvent.click(item("Activate system (Warfare: no token placed)"));
    await flush();
    expect(mocks.activateSystem).toHaveBeenCalledExactlyOnceWith("NE3c");
    expect(menu()).toBeNull();
  });

  it("Warfare variant stays open when the normal legality gate would close it", async () => {
    render(<Harness />);
    askWarfare();
    expect(menu()).not.toBeNull();
    // Same state move that closes a normal ask (the system became the active one):
    // a Warfare ask is exempt from the normal activation legality gate.
    mocks.gameState = { phase: "action", activeTurnPlayer: "red", activeSystem: "NE3c" };
    act(() =>
      useAppStore.setState({
        activationAsk: { position: "NE3c", x: 40, y: 50, warfare: true },
      }),
    );
    await flush();
    expect(menu()).not.toBeNull();
    expect(menu()).toHaveTextContent("Warfare: no token placed");
  });

  it("closes itself when the target stops being legal", async () => {
    render(<Harness />);
    ask();
    expect(menu()).not.toBeNull();
    mocks.gameState = { phase: "action", activeTurnPlayer: "red", activeSystem: "NE3c" };
    // A fresh render with the new state (the menu re-renders) closes the ask.
    act(() => useAppStore.setState({ activationAsk: { position: "NE3c", x: 40, y: 50 } }));
    await flush();
    expect(menu()).toBeNull();
    expect(mocks.activateSystem).not.toHaveBeenCalled();
  });
});
