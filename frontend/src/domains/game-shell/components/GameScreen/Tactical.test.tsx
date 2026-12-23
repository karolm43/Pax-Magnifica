import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { expect, it, vi } from "vitest";
import { Side } from "./Tactical";

const state = vi.hoisted(() => ({ activeSystem: "101", tacticalStep: "MOVEMENT", turnStartedAt: 1 }));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: { ...state } }) }));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => ({ tiles: {}, playerData: [] }) }));
vi.mock("@/domains/game-shell/components/TacticalActionWindow/useTacticalRun", async (original) => ({
  ...(await original<object>()),
  useTacticalRun: () => ({ position: "101", step: state.tacticalStep, turnColor: "red" }),
}));
vi.mock("./Log", () => ({ Log: () => null }));
vi.mock("@/domains/tutorial/HelpPopover", () => ({ HelpPopover: () => null }));

const table = () => <MemoryRouter><Side /></MemoryRouter>;
const steps = () => within(screen.getByRole("list", { name: "Steps" })).getAllByRole("listitem");

it("marks the current step, and the steps that had nothing to resolve as skipped", () => {
  const { rerender } = render(table());
  expect(steps()[0]).toHaveAttribute("aria-current", "step");

  // No Space Cannon and no battle: the engine went straight on to the invasion.
  state.tacticalStep = "INVASION";
  rerender(table());
  expect(steps().map((li) => li.dataset.status)).toEqual(["done", "skipped", "skipped", "active", "upcoming"]);
  expect(within(steps()[1]).getByLabelText("skipped")).toBeInTheDocument();

  // The next action starts clean.
  Object.assign(state, { activeSystem: "202", tacticalStep: "SPACE_CANNON", turnStartedAt: 2 });
  rerender(table());
  expect(steps().map((li) => li.dataset.status)).toEqual(["done", "active", "upcoming", "upcoming", "upcoming"]);
});
