import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { Seats } from "./Seats";

vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: { phase: "action" } }) }));
vi.mock("@/domains/network/useIsSpectator", () => ({ useIsSpectator: () => false }));
vi.mock("@/hooks/useViewerSeat", () => ({ useViewerSeat: () => null }));
vi.mock("@/shared/ui/StrategyCardPicker/useStrategyPicker", () => ({ useStrategyPicker: () => ({ allPicked: true, pickOrder: [] }) }));
vi.mock("@/domains/tutorial/CoachSection", () => ({ CoachSection: () => null }));
vi.mock("./TableStatus", () => ({ TableStatus: ({ float }: { float?: string }) => <p data-float={float}>Your move</p> }));

describe("Seats", () => {
  it("whose move it is stays in sight when the players are folded away", () => {
    render(<MemoryRouter><Seats /></MemoryRouter>);
    const column = screen.getByRole("region", { name: "Players", hidden: true });
    expect(within(column).getByText("Your move")).not.toHaveAttribute("data-float");

    fireEvent.click(screen.getByRole("button", { name: "Fold the players" }));
    expect(column).toHaveAttribute("inert");
    // Once, and outside the folded column.
    expect(column).not.toContainElement(screen.getByText("Your move"));
    expect(screen.getByText("Your move")).toHaveAttribute("data-float", "tab");
  });
});
