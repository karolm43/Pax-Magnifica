import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { PhaseSweep } from "./PhaseSweep";

const state = vi.hoisted(() => ({ phase: "strategy" }));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: state }) }));
vi.mock("@/api/useBoardEditor", () => ({ useActivityFeed: () => ({}) }));
vi.mock("@/domains/network/useNetworkMe", () => ({ useNetworkMe: () => ({}) }));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => ({ gameRound: 2 }) }));
vi.mock("@/state/appStore", () => ({ useSettingsStore: () => false }));

it.each([
  ["strategy", "action", "Action Phase"],
  ["action", "status.scoring", "Status Phase"],
])("announces %s to %s once on the band without posting a second notice", (from, to, title) => {
  state.phase = from;
  const { rerender } = render(<PhaseSweep />);
  expect(screen.queryByRole("status")).toBeNull();
  state.phase = to;
  rerender(<PhaseSweep />);
  rerender(<PhaseSweep />);
  expect(screen.getByRole("status", { name: `${title} begins` })).toHaveTextContent(title);
});
