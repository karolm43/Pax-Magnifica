import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Tile } from "@/entities/game/types";
import { useAppStore } from "@/state/appStore";
import { MoveUnitPicker } from "./MoveUnitPicker";
import type { MoveRouteData } from "./routeTypes";

vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ playerData: [], tiles: {} }),
}));

const route: MoveRouteData = {
  active: "201",
  route: ["101", "201"],
  reason: "",
  alternatives: [["101", "201"]],
  waypoints: [],
  ships: [
    {
      baseType: "carrier",
      count: 2,
      capacity: 4,
      reachable: true,
      alone: true,
      withShips: [],
      bonusOptions: [],
      bonusMax: 0,
      reason: "",
    },
    {
      baseType: "dreadnought",
      count: 1,
      capacity: 1,
      reachable: false,
      alone: false,
      withShips: [],
      bonusOptions: [],
      bonusMax: 0,
      reason: "out of range",
    },
  ],
  cargo: [
    { position: "101", zone: "space", baseType: "fighter", count: 3, capacityUsed: 1 },
    { position: "101", zone: "tau", baseType: "infantry", count: 2, capacityUsed: 1 },
  ],
  riftNodes: [],
  riftRolls: false,
  bonuses: [],
};

const tiles = [
  { position: "101", systemId: "19", properties: { x: 100, y: 100 } },
  { position: "201", systemId: "20", properties: { x: 500, y: 100 } },
] as unknown as Tile[];

function renderPicker() {
  return render(
    <>
      <div data-table-scroller="">
        <div data-testid="board" />
        <div data-route-pick="true" data-testid="route-target" />
        <MoveUnitPicker tiles={tiles} contentSize={{ width: 2000, height: 2000 }} mapZoom={1} />
      </div>
      <div data-docked="" data-testid="tactical panel" />
      <div data-testid="hand" />
    </>,
  );
}

/** jsdom has no PointerEvent: a MouseEvent of the pointer type carries the coordinates. */
function press(fromX: number, toX: number, on: Element = screen.getByTestId("board")) {
  const fire = (type: string, x: number) =>
    act(() => {
      on.dispatchEvent(
        new MouseEvent(type, { bubbles: true, button: 0, clientX: x, clientY: 10 }),
      );
    });
  fire("pointerdown", fromX);
  fire("pointerup", toX);
}

const card = (name: RegExp) => screen.getByRole("button", { name });

describe("MoveUnitPicker", () => {
  beforeEach(() => {
    act(() => {
      useAppStore.setState({ movePlan: [], gravityDrive: false, tempesta: false, imperator: false });
      useAppStore.getState().openMoveDraft("101", "sol");
      useAppStore.getState().setMoveDraftRoute(route);
    });
  });
  afterEach(() => act(() => useAppStore.setState({ moveDraft: null, movePlan: [] })));

  it("opens with nothing selected and shows selected/available per unit card", () => {
    renderPicker();
    expect(card(/Carrier II: 0 of 2 selected/)).toBeInTheDocument();
    expect(card(/Fighter.*: 0 of 3 selected/)).toBeInTheDocument();
    // Ground forces on a planet carry the planet's name.
    expect(card(/Spec Ops II \(tau\): 0 of 2 selected/i)).toBeInTheDocument();
    // An unreachable ship is shown but cannot be picked.
    expect(card(/Dreadnought II: 0 of 0 selected/)).toBeDisabled();
    expect(useAppStore.getState().movePlan).toHaveLength(0);
  });

  it("card click selects units without touching the flight plan; the counter's × clears", () => {
    renderPicker();
    fireEvent.click(card(/Carrier II: 0 of 2/));
    fireEvent.click(card(/Carrier II: 1 of 2/));
    expect(card(/Carrier II: 2 of 2 selected/)).toBeInTheDocument();
    expect(useAppStore.getState().movePlan).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: /Clear .*Carrier/ }));
    expect(card(/Carrier II: 0 of 2 selected/)).toBeInTheDocument();
  });

  it("Add stages the leg into the flight plan and closes the picker", () => {
    renderPicker();
    fireEvent.click(card(/Carrier II: 0 of 2/));
    fireEvent.click(card(/Fighter.*: 0 of 3/));
    fireEvent.click(screen.getByRole("button", { name: /Add 2/ }));
    const { movePlan, moveDraft } = useAppStore.getState();
    expect(moveDraft).toBeNull();
    expect(movePlan).toHaveLength(1);
    expect(Object.values(movePlan[0].picks).map((p) => [p.baseType, p.count])).toEqual([
      ["carrier", 1],
      ["fighter", 1],
    ]);
  });

  it("× closes without leaving anything in the flight plan", () => {
    renderPicker();
    fireEvent.click(card(/Carrier II: 0 of 2/));
    fireEvent.click(screen.getByRole("button", { name: "Close unit picker" }));
    expect(useAppStore.getState().moveDraft).toBeNull();
    expect(useAppStore.getState().movePlan).toHaveLength(0);
  });

  it("points at free cargo space, stages without cargo and never preselects it", () => {
    renderPicker();
    expect(screen.queryByRole("status")).toBeNull();
    fireEvent.click(card(/Carrier II: 0 of 2/));
    fireEvent.click(card(/Carrier II: 1 of 2/));
    expect(screen.getByRole("status")).toHaveTextContent(
      "8 free cargo slots - load fighters or ground forces?",
    );
    expect(card(/Fighter.*: 0 of 3 selected/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Add 2, no cargo" }));
    expect(Object.values(useAppStore.getState().movePlan[0].picks).map((p) => p.baseType)).toEqual([
      "carrier",
    ]);
  });

  it("picking cargo changes the label; the strip goes when nothing is left to load", () => {
    renderPicker();
    fireEvent.click(card(/Carrier II: 0 of 2/));
    fireEvent.click(card(/Carrier II: 1 of 2/));
    fireEvent.click(card(/Fighter.*: 0 of 3/));
    expect(screen.getByRole("button", { name: "Add 3" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("7 free cargo slots");
    fireEvent.click(card(/Fighter.*: 1 of 3/), { shiftKey: true });
    fireEvent.click(card(/Spec Ops.*: 0 of 2/), { shiftKey: true });
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByRole("button", { name: "Add 7" })).toBeInTheDocument();
  });

  it.each(["tactical panel", "hand", "route-target"])("a click on the %s keeps the pick", (id) => {
    renderPicker();
    fireEvent.click(card(/Carrier II: 0 of 2/));
    press(10, 11, screen.getByTestId(id));
    expect(Object.keys(useAppStore.getState().moveDraft?.picks ?? {})).toHaveLength(1);
  });

  it("clicking the empty board drops the unstaged leg, a map pan does not", () => {
    renderPicker();
    fireEvent.click(card(/Carrier II: 0 of 2/));
    press(10, 80);
    expect(useAppStore.getState().moveDraft).not.toBeNull();
    press(10, 11);
    expect(useAppStore.getState().moveDraft).toBeNull();
    expect(useAppStore.getState().movePlan).toHaveLength(0);
  });
});
