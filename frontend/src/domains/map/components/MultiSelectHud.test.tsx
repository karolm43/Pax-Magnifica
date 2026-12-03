import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { MultiSelectHud } from "./MultiSelectHud";
import { summarizeSelection } from "./UnitStack/selectionCapacity";

const players = vi.hoisted(() => [{ faction: "sol", unitsOwned: ["sol_carrier", "fighter"] }]);
vi.mock("@/state/useGameContext", () => ({ useGameData: () => ({ playerData: players }) }));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: { activeSystem: "201" } }) }));

const select = (fighters: number, carriers: number) => {
  const item = (asyncId: string, count: number) => ({ asyncId, fromZone: "space", count });
  const items = {
    ...(carriers ? { "cv|space": item("cv", carriers) } : {}),
    "ff|space": item("ff", fighters),
  };
  const selection = { fromPosition: "101", faction: "sol", items };
  act(() => useAppStore.setState({ multiSelect: selection }));
  return summarizeSelection(selection, players as never);
};
const states = () =>
  [...screen.getByRole("img", { name: /cargo slots filled/ }).children].map((pip) =>
    pip.getAttribute("data-state"),
  );

describe("MultiSelectHud", () => {
  afterEach(() => act(() => useAppStore.setState({ multiSelect: null })));

  it("draws filled and free cargo slots of a Ctrl selection", () => {
    render(<MultiSelectHud />);
    const { capacity } = select(1, 1);
    expect(screen.getByText("Selected 2")).toBeInTheDocument();
    expect(states()).toEqual(["filled", ...Array<string>(capacity - 1).fill("free")]);
    // Right click on a Ctrl selection takes units OUT, so the drag hint does not belong here.
    expect(screen.queryByText(/Right-click/)).toBeNull();
  });

  it("marks cargo beyond the capacity", () => {
    render(<MultiSelectHud />);
    select(2, 0);
    expect(states()).toEqual(["over", "over"]);
  });
});
