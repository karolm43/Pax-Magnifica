import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { StrategyPrimaryStepModal } from "./StrategyPrimaryStepModal";

const promptState = vi.hoisted(() => ({
  data: { kind: "primary", step: "choose" } as unknown,
}));

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g" }) }));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({
    data: {
      pendingStrategy: { ownerId: "p1", initiative: 3, step: "choose" },
      seatingOrder: [],
      speaker: null,
    },
  }),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [{ discordId: "p1" }],
    strategyCards: [],
  }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ strategyPrimaryStep: vi.fn() }),
}));
vi.mock("@/domains/strategy/strategyPrompt", () => ({
  useStrategyPrompt: () => ({ data: promptState.data }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({ useCanActAs: () => () => true }));
vi.mock("@/domains/strategy/cards", async () => {
  const { useState } = await import("react");
  return {
    PRIMARY_VIEWS: {
      3: () => {
        const [picks, setPicks] = useState(0);
        return (
          <button type="button" onClick={() => setPicks((n) => n + 1)}>
            Picks: {picks}
          </button>
        );
      },
    },
    PRIMARY_STEP_MODE: {},
    PRIMARY_MODAL_SIZE: {},
  };
});
vi.mock("@/domains/strategy/PromptDock", () => ({
  PromptDock: ({ children }: { children: ReactNode }) => <div>{children}</div>,
}));

function addBlockingScene(): HTMLElement {
  const scene = document.createElement("div");
  scene.setAttribute("data-blocking-scene", "");
  document.body.append(scene);
  return scene;
}

beforeEach(() => {
  promptState.data = { kind: "primary", step: "choose" };
});

afterEach(() => {
  cleanup();
  // Only the scene markers go: wiping <body> would detach the ds portal root the
  // dialogs portal into, and later tests would render into a detached node.
  document.querySelectorAll("[data-blocking-scene]").forEach((el) => el.remove());
});

describe("StrategyPrimaryStepModal", () => {
  it("names the dialog for screen readers, even though the card view draws its own header", () => {
    render(<StrategyPrimaryStepModal />);
    expect(screen.getByRole("dialog", { name: /primary/i })).toBeInTheDocument();
  });

  it("stays mounted but not visible while a blocking scene is open, then appears with its picks when the scene closes (T-0490)", async () => {
    const scene = addBlockingScene();
    render(<StrategyPrimaryStepModal />);

    // `hidden: true` - a concealed dialog is out of the accessibility tree.
    const dialog = screen.getByRole("dialog", { name: /primary/i, hidden: true });
    expect(dialog).toBeInTheDocument();
    expect(dialog).not.toBeVisible();

    // A pick made before the scene closes survives: the window was never unmounted.
    fireEvent.click(screen.getByRole("button", { name: "Picks: 0", hidden: true }));
    expect(screen.getByRole("button", { name: "Picks: 1", hidden: true })).toBeInTheDocument();

    await act(() => {
      scene.remove();
      return Promise.resolve();
    });
    await waitFor(() => expect(dialog).toBeVisible());
    expect(screen.getByRole("button", { name: "Picks: 1" })).toBeInTheDocument();
  });

  it("shows the card header (name and hue) above Loading... while the prompt loads (PT-09)", () => {
    promptState.data = null;
    render(<StrategyPrimaryStepModal />);

    expect(screen.getByText("Loading...")).toBeInTheDocument();
    const title = screen.getByText("POLITICS");
    expect(title).toBeInTheDocument();
    let el: HTMLElement | null = title;
    let hue: string | null = null;
    while (el && hue == null) {
      hue = el.style?.getPropertyValue("--sc-hue") || null;
      el = el.parentElement;
    }
    expect(hue).toBe("#fff200");
  });
});
