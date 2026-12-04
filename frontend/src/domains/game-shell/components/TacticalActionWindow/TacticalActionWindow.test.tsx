import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setTableView } from "@/domains/navigation/tableNav";
import { TacticalActionWindow } from "./TacticalActionWindow";

const mocks = vi.hoisted(() => ({ step: "MOVEMENT", pending: null as { target: string } | null }));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({
    data: { activeSystem: "101", activeTurnPlayer: "red", tacticalStep: mocks.step },
  }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useSpaceCannon: () => ({
    data: { isOpen: true, queue: ["winnu"], responded: [], current: "winnu", pending: mocks.pending },
  }),
}));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => ({ tiles: {} }) }));
vi.mock("@/domains/network/useNetworkMe", () => ({ useNetworkMe: () => ({ data: { network: true } }) }));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => ({ faction: "sol", color: "red" }),
}));
vi.mock("./TacticalActionPanel", () => ({ TacticalActionPanel: () => <p>Steps</p> }));

const tacticalWindow = () => screen.queryByRole("complementary", { name: "Tactical action" });

describe("TacticalActionWindow over the player areas", () => {
  beforeEach(() => {
    mocks.step = "MOVEMENT";
    mocks.pending = null;
  });
  afterEach(() => act(() => setTableView("board")));

  it("folds to a tab with the current step, with the clean view hiding it too", () => {
    render(<TacticalActionWindow />);
    expect(tacticalWindow()).toHaveAttribute("data-chrome");
    act(() => setTableView("areas"));
    expect(tacticalWindow()).toBeNull();
    expect(screen.getByRole("button", { name: "Tactical action" })).toHaveTextContent("1/5");
    act(() => setTableView("board"));
    expect(tacticalWindow()).toBeInTheDocument();
  });

  it("stays in view while the viewer has Space Cannon hits to assign", () => {
    mocks.step = "SPACE_CANNON";
    mocks.pending = { target: "sol" };
    render(<TacticalActionWindow />);
    act(() => setTableView("areas"));
    expect(tacticalWindow()).toBeInTheDocument();
    expect(tacticalWindow()).not.toHaveAttribute("data-chrome");
    expect(tacticalWindow()).toHaveAttribute("data-needs-viewer");
  });
});
