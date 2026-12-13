/*
 * MovementStepPanel hint (T-0489, PT-17): once the fleet has moved (`tacticalMoved`), the
 * step prompt already says "Your fleet has arrived" - the panel must not also claim that
 * no ships can reach this system. Before the move, the no-sources hint still shows.
 */
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MovementStepPanel } from "./MovementStepPanel";

const gameState = vi.hoisted(() => ({ tacticalMoved: false }));

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "test" }) }));

vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [{ color: "red", faction: "sol", techs: [] }],
  }),
}));

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { tacticalMoved: gameState.tacticalMoved } }),
}));

// No system is reachable: the move-range sources are empty.
vi.mock("@/api/useBoardEditor", () => ({
  useMoveRange: () => ({ data: { sources: {} } }),
}));

vi.mock("@/domains/invasion/invasionUi", () => ({
  usePlayerLook: () => () => ({ rgb: "255 0 0" }),
}));

vi.mock("@/domains/movement/useFlightPlan", () => ({
  useFlightPlan: () => ({
    legs: [],
    incoming: { nonFighterShips: 0, fighters: 0, capacity: 0, groundForces: 0 },
    separateOrderAsked: false,
    separateOrder: null,
    setSeparateOrder: () => {},
  }),
}));

vi.mock("@/domains/movement/MoveRouteBox", () => ({ MoveRouteBox: () => null }));
vi.mock("@/domains/movement/FlightPlanList", () => ({ FlightPlanList: () => null }));
vi.mock("@/domains/map/components/FleetPoolWarning", () => ({
  FleetPoolWarning: () => null,
}));
vi.mock("@/shared/ui/ActiveTechs/ActiveTechs", () => ({ ActiveTechs: () => null }));

function renderPanel(tacticalMoved: boolean) {
  gameState.tacticalMoved = tacticalMoved;
  return render(
    <MovementStepPanel activeSystem="18" activePlayerColor="red" />,
  );
}

describe("MovementStepPanel no-sources hint (PT-17)", () => {
  it("moved + no sources -> no 'No ships can reach this system' line", () => {
    renderPanel(true);
    expect(screen.queryByText(/No ships can reach this system/)).toBeNull();
  });

  it("not moved + no sources -> the hint still shows", () => {
    renderPanel(false);
    expect(screen.getByText(/No ships can reach this system/)).toBeTruthy();
  });
});
