import { StrictMode } from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TacticalTrail } from "./TacticalTrail.tsx";

const mocks = vi.hoisted(() => ({
  gameState: null as Record<string, unknown> | null,
}));

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.gameState }),
}));
vi.mock("react-router-dom", () => ({
  useParams: () => ({ mapid: "map-1" }),
}));

beforeEach(() => {
  mocks.gameState = {
    phase: "action",
    activeSystem: "101",
    tacticalStep: "MOVEMENT",
    tacticalMoved: false,
  };
});

const currentItems = (root: HTMLElement) =>
  within(root).getAllByRole("listitem", { current: "step" });

describe("TacticalTrail", () => {
  it("closes the full trail on an outside click", async () => {
    const user = userEvent.setup();
    render(<TacticalTrail />);
    const toggle = screen.getByRole("button", { name: "All turn steps" });
    await user.click(toggle);
    expect(screen.getByRole("list", { name: "All tactical steps" })).toBeVisible();
    await user.click(document.body);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("list", { name: "All tactical steps" })).toBeNull();
  });

  it("remembers a resolved battle only for its own action", () => {
    mocks.gameState = { phase: "action", activeSystem: "101", tacticalStep: "SPACE_COMBAT" };
    const view = render(<TacticalTrail />);
    mocks.gameState = { ...mocks.gameState, tacticalStep: "INVASION", tacticalMoved: true };
    view.rerender(<TacticalTrail />);
    expect(screen.getByRole("button", { name: "All turn steps" })).not.toHaveTextContent("skipped");
    mocks.gameState = { ...mocks.gameState, activeSystem: "102" };
    view.rerender(<TacticalTrail />);
    expect(screen.getByRole("button", { name: "All turn steps" })).toHaveTextContent("1 skipped");
  });

  it("renders the trail as one navigation landmark with a single current item", () => {
    render(<TacticalTrail />);
    const nav = screen.getByRole("navigation", { name: "Turn steps" });
    expect(
      within(nav).getByRole("list", { name: "Phases" }),
    ).toBeInTheDocument();
    expect(
      within(nav).getByRole("list", { name: "Tactical action steps" }),
    ).toBeInTheDocument();
    expect(nav).not.toHaveTextContent("Strategy");
    expect(nav).not.toHaveTextContent("Space cannon offense");

    const current = currentItems(nav);
    expect(current).toHaveLength(1);
    expect(current[0]).toHaveTextContent("Move ships");

    fireEvent.click(
      within(nav).getByRole("button", { name: "All turn steps" }),
    );
    expect(screen.getByRole("list", { name: "All phases" })).toHaveTextContent(
      "Strategy",
    );
    const steps = screen.getByRole("list", { name: "All tactical steps" });
    expect(steps).toHaveTextContent("Space cannon offense");
    const activation = within(steps).getAllByRole("listitem")[0];
    expect(activation).toHaveTextContent("Activation");
    expect(activation).toHaveAttribute("data-status", "done");
    expect(activation?.querySelector("svg")).not.toBeNull();
  });

  it("counts skipped steps and names them in the disclosure", () => {
    mocks.gameState = {
      phase: "action",
      activeSystem: "101",
      tacticalMoved: true,
      tacticalStep: "INVASION",
      activeInvasion: { phase: "COMMIT" },
    };
    render(<TacticalTrail />);
    const button = screen.getByRole("button", { name: "All turn steps" });
    expect(button).toHaveTextContent("1 skipped");
    fireEvent.click(button);
    expect(
      screen.getByRole("list", { name: "All tactical steps" }),
    ).toHaveTextContent("Space combatSkipped");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveFocus();
  });

  it("renders the phases alone when no tactical action is running", () => {
    mocks.gameState = {
      phase: "action",
      activeSystem: null,
      tacticalStep: null,
    };
    render(<TacticalTrail />);
    const nav = screen.getByRole("navigation", { name: "Turn steps" });
    expect(
      within(nav).queryByRole("list", { name: "Tactical action steps" }),
    ).toBeNull();
    const current = currentItems(nav);
    expect(current).toHaveLength(1);
    expect(current[0]).toHaveTextContent("Action");
  });

  it("lights Space cannon offense under Movement and stays single-current under StrictMode", () => {
    mocks.gameState = {
      phase: "action",
      activeSystem: "101",
      tacticalStep: "SPACE_CANNON",
      tacticalMoved: true,
    };
    render(
      <StrictMode>
        <TacticalTrail />
      </StrictMode>,
    );
    const nav = screen.getByRole("navigation", { name: "Turn steps" });
    const current = currentItems(nav);
    expect(current).toHaveLength(1);
    expect(current[0]).toHaveTextContent("Space cannon offense");
  });

  it("shows a spectator the current step without any seat or active player", () => {
    mocks.gameState = {
      phase: "action",
      activeSystem: "101",
      tacticalStep: "INVASION",
      activeInvasion: { system: "101", phase: "GROUND_COMBAT" },
      activePlayer: null,
    };
    render(<TacticalTrail />);
    const nav = screen.getByRole("navigation", { name: "Turn steps" });
    const current = currentItems(nav);
    expect(current).toHaveLength(1);
    expect(current[0]).toHaveTextContent("Ground combat");
    expect(
      within(nav).getByRole("list", { name: "Invasion steps" }),
    ).toBeInTheDocument();
  });
});
