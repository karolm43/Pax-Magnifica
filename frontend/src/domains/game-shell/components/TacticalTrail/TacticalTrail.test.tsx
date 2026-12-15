import { StrictMode } from "react";
import { render, screen, within } from "@testing-library/react";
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
  root.querySelectorAll('[aria-current="step"]');

describe("TacticalTrail", () => {
  it("renders the trail as one navigation landmark with a single current item", () => {
    render(<TacticalTrail />);
    const nav = screen.getByRole("navigation", { name: "Turn steps" });
    expect(within(nav).getByRole("list", { name: "Phases" })).toBeInTheDocument();
    expect(
      within(nav).getByRole("list", { name: "Tactical action steps" }),
    ).toBeInTheDocument();
    expect(within(nav).getByText("Strategy")).toBeInTheDocument();
    expect(within(nav).getByText("Move ships")).toBeInTheDocument();

    const current = currentItems(nav);
    expect(current).toHaveLength(1);
    expect(current[0]).toHaveTextContent("Move ships");

    const activation = within(nav).getByText("Activation").closest("li");
    expect(activation).toHaveAttribute("data-status", "done");
    expect(activation?.querySelector("svg")).not.toBeNull();
  });

  it("renders the phases alone when no tactical action is running", () => {
    mocks.gameState = { phase: "action", activeSystem: null, tacticalStep: null };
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
