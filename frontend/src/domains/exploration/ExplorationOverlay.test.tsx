/*
 * Render-level shell test (T-0529 attempt 2): the exploration dialog itself carries the shared
 * scene shell - the `sceneShell` class and `--scene-z` layer on the dialog, with the panel as
 * its measured child - not just the source wiring the layout test greps for. The hooks around
 * the window are mocked with one revealed card; everything inside ExplorationWindow is real.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import shellStyles from "@/ds/FullscreenWindow.module.css";
import styles from "./ExplorationOverlay.module.css";

vi.mock("react-router-dom", () => ({ useParams: () => ({}) }));
vi.mock("@tanstack/react-query", () => ({
  useQueryClient: () => ({ invalidateQueries: () => Promise.resolve() }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { activeExploration: { system: "000" }, productionGrant: null } }),
}));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => ({ tiles: {} }) }));
vi.mock("@/domains/invasion/invasionUi", () => ({
  usePlayerLook: () => () => ({ name: "Sol", rgb: "1 2 3" }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({ useCanActAsFaction: () => () => true }));
vi.mock("@/domains/dice/diceGate", () => ({ useAfterDice: () => true }));
vi.mock("./useExploration", () => ({
  useExploration: () => ({
    data: {
      active: true,
      player: "sol",
      position: "000",
      queue: [],
      current: {
        planet: "lodor",
        card: {
          cardId: "abandonedkeel1",
          name: "Abandoned Keel",
          deck: "industrial",
          resolution: "Instant",
          text: "Gain 2 trade goods.",
          flavorText: "",
        },
        options: [{ id: "gain", label: "Gain 2 trade goods", enabled: true, reason: "", params: [] }],
      },
      log: [],
      done: false,
    },
  }),
  useExplorationActions: () => ({
    draw: () => Promise.resolve(),
    choose: () => Promise.resolve(),
    resolve: () => Promise.resolve(),
    finish: () => Promise.resolve(),
  }),
}));

import { ExplorationOverlay } from "./ExplorationOverlay";

describe("ExplorationOverlay on the scene shell", () => {
  it("renders the dialog with the shell class, scene layer, markers and panel child", () => {
    render(<ExplorationOverlay />);
    const dialog = screen.getByRole("dialog", { name: "Exploration of 000" });
    expect(dialog.className.split(" ")).toContain(shellStyles.sceneShell);
    expect(dialog.style.getPropertyValue("--scene-z")).toBe("var(--z-exploration-overlay)");
    expect(dialog).toHaveAttribute("data-fullscreen-overlay");
    expect(dialog).toHaveAttribute("data-blocking-scene");
    expect(dialog.firstElementChild?.className.split(" ")).toContain(styles.panel);
    expect(screen.getByText("Abandoned Keel")).toBeTruthy();
  });

  it("heads the panel with the shared scene heading: title, explorer and Hide (T-0775)", () => {
    render(<ExplorationOverlay />);
    const panel = screen.getByRole("dialog", { name: "Exploration of 000" }).firstElementChild!;
    const header = panel.firstElementChild as HTMLElement;
    expect(header.tagName).toBe("HEADER");
    expect(header).toHaveAttribute("data-scene-heading");
    expect(header.className.split(" ")).toContain(styles.head);
    expect(header.textContent).toContain("Exploration");
    expect(header.querySelector("small")?.textContent).toBe("000");
    expect(within(header).getByTitle("Exploring player").textContent).toContain("Sol");

    fireEvent.click(within(header).getByRole("button", { name: "Hide" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("button", { name: "Exploration - show" })).toBeTruthy();
  });
});
