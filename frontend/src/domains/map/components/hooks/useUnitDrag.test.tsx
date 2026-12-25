import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useState } from "react";
import type { ActionCardInput, FormValue } from "@/api/useActionCard";
import { UnitMovesField, movesOf } from "@/domains/offers/UnitMovesField";
import { useHeldStore } from "@/domains/presence/heldStore";
import { useAppStore, useSettingsStore } from "@/state/appStore";
import { useUnitHand } from "../../unitHandStore";
import { MultiSelectHud } from "../MultiSelectHud";
import { summarizeSelection } from "../UnitStack/selectionCapacity";
import { UnitDragGhost, tiltFor } from "../UnitDragGhost";
import { ACTIVATE_FIRST_NOTICE, useUnitDrag, type UnitDragData } from "./useUnitDrag";

const mocks = vi.hoisted(() => ({
  gameState: {} as Record<string, unknown>,
  moveShips: vi.fn(),
  moveUnit: vi.fn(),
}));
const players = vi.hoisted(() => [
  {
    faction: "sol",
    color: "red",
    discordId: "p1",
    active: true,
    passed: false,
    // Fighter I rides as cargo (Fighter II would fly on its own).
    unitsOwned: ["sol_carrier", "cruiser", "fighter"],
  },
]);
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ playerData: players, tiles: {} }),
}));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: mocks.gameState }) }));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => ({ moveShips: mocks.moveShips, moveUnit: mocks.moveUnit }),
}));
vi.mock("@/domains/network/useNetworkMe", async (original) => ({
  ...(await original<typeof import("@/domains/network/useNetworkMe")>()),
  useNetworkMe: () => ({ data: { network: false } }),
}));

function Stack({ name, ...data }: UnitDragData & { name: string }) {
  const { ghost, dragRef, onClickCapture, onContextMenuCapture } = useUnitDrag(data);
  return (
    <>
      <button
        type="button"
        ref={dragRef}
        onClickCapture={onClickCapture}
        onContextMenuCapture={onContextMenuCapture}
        data-ship-async={data.asyncId}
        data-ship-faction={data.faction}
        data-ship-pos={data.fromPosition}
        data-ship-zone={data.fromZone}
        data-ship-count={data.count}
      >
        {name}
      </button>
      <UnitDragGhost ghost={ghost} faction={data.faction} colorAlias="red" />
    </>
  );
}

const home = { fromPosition: "101", fromZone: "space", faction: "sol" };
function Board() {
  return (
    <>
      <div id="tile-101">
        <Stack name="carriers" {...home} asyncId="cv" count={1} />
        <Stack name="cruisers" {...home} asyncId="ca" count={2} />
        <Stack name="fighters" {...home} asyncId="ff" count={9} />
        <Stack name="dock" {...home} fromZone="jord" asyncId="sd" count={1} />
      </div>
      <div id="tile-102">
        <Stack name="far fighters" {...home} fromPosition="102" asyncId="ff" count={2} />
        <Stack name="pirates" {...home} faction="mentak" asyncId="ff" count={2} />
      </div>
      <div id="tile-201">
        active system
        <Stack name="landed" {...home} fromPosition="201" fromZone="jord" asyncId="gf" count={2} />
      </div>
      <MultiSelectHud />
    </>
  );
}

const stack = (name: string) => screen.getByRole("button", { name });
/** jsdom has no layout and no PointerEvent: the element under the pointer is set by hand. */
let under: Element | null = null;
const pointer = (type: string, init: MouseEventInit = {}) =>
  act(() => {
    window.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true, ...init }));
  });
function moveTo(el: Element | null, init: MouseEventInit = {}) {
  under = el;
  pointer("pointermove", { clientX: 200, clientY: 200, ...init });
}
function grab(name: string) {
  fireEvent.mouseDown(stack(name), { button: 0, clientX: 10, clientY: 10 });
  moveTo(stack(name));
}
function rightClick(name: string, init: MouseEventInit = {}) {
  under = stack(name);
  fireEvent.mouseDown(under, { button: 2, clientX: 200, clientY: 200, ...init });
  return fireEvent.contextMenu(under);
}
const held = () =>
  Object.fromEntries(useHeldStore.getState().pieces.map((p) => [p.id, p.count]));
const drop = (id: string) => {
  under = document.getElementById(id);
  pointer("pointerup", { clientX: 300, clientY: 300 });
};

describe("useUnitDrag", () => {
  beforeEach(() => {
    mocks.gameState = {
      phase: "action",
      activeTurnPlayer: "red",
      activeSystem: "201",
      tacticalStep: "MOVEMENT",
    };
    document.elementFromPoint = () => under;
    useSettingsStore.setState((s) => ({ settings: { ...s.settings, freeUnitDrag: false } }));
  });
  afterEach(() => {
    pointer("pointercancel");
    act(() =>
      useAppStore.setState({ multiSelect: null, moveDraft: null, waitingDrafts: [], notice: null, effectMove: null }),
    );
    vi.clearAllMocks();
  });

  it("puts the dragged stack into the hand as sprites and empties the hand on the drop", () => {
    render(<Board />);
    grab("cruisers");
    expect(held()).toEqual({ ca: 2 });
    expect(screen.getByRole("group", { name: "Held pieces" }).querySelectorAll("[role=img]")).toHaveLength(2);
    drop("tile-201");
    expect(held()).toEqual({});
    expect(useUnitHand.getState().hand).toBeNull();
    expect(useAppStore.getState().moveDraft?.picks).toMatchObject({
      "ship|101|space|cruiser": { count: 2 },
    });
  });

  it("drops from two systems keep both picks (T-0879)", () => {
    render(<Board />);
    grab("cruisers");
    drop("tile-201");
    grab("carriers");
    drop("tile-201");
    grab("far fighters");
    drop("tile-201");
    const { moveDraft, waitingDrafts } = useAppStore.getState();
    expect(moveDraft).toMatchObject({ from: "102", auto: true });
    expect(waitingDrafts.map((d) => [d.from, Object.keys(d.picks).sort()])).toEqual([
      ["101", ["ship|101|space|carrier", "ship|101|space|cruiser"]],
    ]);
  });

  it("a planet to space drag inside the active system leaves the flight plan alone (T-0879)", () => {
    render(<Board />);
    grab("landed");
    expect(held()).toEqual({ gf: 2 });
    drop("tile-201");
    expect(useAppStore.getState().moveDraft).toBeNull();
    expect(mocks.moveShips).not.toHaveBeenCalled();
    expect(mocks.moveUnit).not.toHaveBeenCalled();
    // A pick that is already open stays as it is.
    grab("cruisers");
    drop("tile-201");
    const before = useAppStore.getState().moveDraft;
    grab("landed");
    drop("tile-201");
    expect(useAppStore.getState().moveDraft).toBe(before);
  });

  it("right click takes one unit along, Shift + right click as many as fit", () => {
    render(<Board />);
    grab("carriers");
    const capacity = summarizeSelection(useUnitHand.getState().hand!.selection, players as never).capacity;
    expect(capacity).toBeGreaterThan(1);
    expect(screen.getByText("Right-click units to take them along")).toBeInTheDocument();

    // The system window behind the right click must not open.
    expect(rightClick("fighters")).toBe(false);
    expect(held()).toEqual({ cv: 1, ff: 1 });
    expect(screen.getByRole("img", { name: `1 of ${capacity} cargo slots filled` })).toBeInTheDocument();

    rightClick("fighters", { shiftKey: true });
    expect(held()).toEqual({ cv: 1, ff: Math.min(9, capacity) });
    expect(useAppStore.getState().multiSelect?.items["ff|space"].count).toBe(Math.min(9, capacity));
    expect(screen.queryByText("Right-click units to take them along")).toBeNull();

    rightClick("fighters");
    expect(screen.getByRole("status")).toHaveTextContent("Cargo space is full");
    // Ships need no cargo space: the whole stack fits.
    rightClick("cruisers", { shiftKey: true });
    expect(held()).toMatchObject({ ca: 2 });

    drop("tile-201");
    expect(Object.keys(useAppStore.getState().moveDraft?.picks ?? {}).sort()).toEqual([
      "cargo|101|space|fighter",
      "ship|101|space|carrier",
      "ship|101|space|cruiser",
    ]);
    expect(useAppStore.getState().multiSelect).toBeNull();
  });

  it("gives no hint when free cargo space has nothing left to take along", () => {
    render(
      <>
        <Stack name="lone carrier" {...home} asyncId="cv" count={1} />
        <Stack name="one fighter" {...home} asyncId="ff" count={1} />
        <Stack name="home dock" {...home} fromZone="jord" asyncId="sd" count={1} />
        <MultiSelectHud />
      </>,
    );
    grab("lone carrier");
    expect(screen.getByText("Right-click units to take them along")).toBeInTheDocument();
    rightClick("one fighter");
    const { hand } = useUnitHand.getState();
    const { used, capacity } = summarizeSelection(hand!.selection, players as never);
    expect(capacity).toBeGreaterThan(used);
    expect(screen.queryByText("Right-click units to take them along")).toBeNull();
  });

  it("refuses other systems, other players and structures with a reason", () => {
    render(<Board />);
    grab("carriers");
    for (const [name, reason] of [
      ["far fighters", "Only units from the same system"],
      ["pirates", "Not your units"],
      ["dock", "Structures cannot move"],
    ]) {
      rightClick(name);
      expect(screen.getByRole("status")).toHaveTextContent(reason);
    }
    expect(held()).toEqual({ cv: 1 });
  });

  it("sweeping over a stack with Ctrl scoops once per entry", () => {
    render(<Board />);
    grab("cruisers");
    moveTo(stack("carriers"), { ctrlKey: true });
    expect(held()).toEqual({ ca: 2, cv: 1 });
    moveTo(stack("fighters"), { ctrlKey: true });
    const full = held().ff;
    expect(full).toBeGreaterThan(1);
    act(() =>
      useAppStore.getState().ctrlUnpickUnit({ ...home, asyncId: "ff" }),
    );
    moveTo(stack("fighters"), { ctrlKey: true });
    expect(useAppStore.getState().multiSelect?.items["ff|space"].count).toBe(full - 1);
    // A foreign stack on the way is passed over without a word.
    moveTo(stack("pirates"), { ctrlKey: true });
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("Esc drops everything back without a move", () => {
    render(<Board />);
    grab("carriers");
    rightClick("fighters");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(held()).toEqual({});
    expect(useAppStore.getState().multiSelect).toBeNull();
    drop("tile-201");
    expect(useAppStore.getState().moveDraft).toBeNull();
    expect(mocks.moveShips).not.toHaveBeenCalled();
  });

  it("says how to start when no system is active", () => {
    mocks.gameState = { ...mocks.gameState, activeSystem: null, tacticalStep: null };
    render(<Board />);
    grab("carriers");
    expect(useAppStore.getState().notice?.text).toBe(ACTIVATE_FIRST_NOTICE);
    rightClick("fighters");
    expect(held()).toEqual({ cv: 1 });
    drop("tile-201");
    expect(mocks.moveUnit).not.toHaveBeenCalled();
  });

  it("God-Mode free drag still moves a single unit anywhere", () => {
    useSettingsStore.setState((s) => ({ settings: { ...s.settings, freeUnitDrag: true } }));
    mocks.gameState = { ...mocks.gameState, activeSystem: null, tacticalStep: null };
    render(<Board />);
    grab("carriers");
    expect(useAppStore.getState().notice).toBeNull();
    drop("tile-102");
    expect(mocks.moveUnit).toHaveBeenCalledWith(
      expect.objectContaining({ asyncId: "cv", toPosition: "102", toZone: "space" }),
    );
  });

  it("an effect move scoops only the units it may move and drops them as one group", () => {
    mocks.gameState = { ...mocks.gameState, activeSystem: null, tacticalStep: null };
    const onDrop = vi.fn();
    act(() =>
      useAppStore.setState({
        effectMove: {
          faction: "sol",
          dests: { "101|carrier": ["102"], "101|cruiser": ["102"] },
          onDrop,
          lines: [],
        },
      }),
    );
    render(<Board />);
    grab("carriers");
    rightClick("fighters");
    expect(screen.getByRole("status")).toHaveTextContent("This effect cannot move that unit");
    rightClick("cruisers");
    drop("tile-102");
    expect(onDrop).toHaveBeenCalledWith(
      [
        { key: "101|carrier", count: 1 },
        { key: "101|cruiser", count: 1 },
      ],
      "102",
    );
  });

  it("Ahk Ravin cargo: click, Ctrl+click and drag pick units from planets and space with no advice", () => {
    mocks.gameState = { ...mocks.gameState, activeSystem: null, tacticalStep: null };
    const onDrop = vi.fn();
    const onPick = vi.fn();
    act(() =>
      useAppStore.setState({
        effectMove: {
          faction: "sol",
          dests: { "201|jord|infantry": ["102"], "101|space|fighter": ["102"] },
          onDrop,
          onPick,
          lines: [],
        },
      }),
    );
    render(<Board />);
    // Plain click and Ctrl+click on a ground force on a planet take it along (no activation advice).
    fireEvent.click(stack("landed"));
    expect(onPick).toHaveBeenLastCalledWith("201|jord|infantry", 1);
    fireEvent.click(stack("landed"), { ctrlKey: true });
    expect(onPick).toHaveBeenLastCalledWith("201|jord|infantry", 1);
    expect(useAppStore.getState().notice).toBeNull();
    expect(useAppStore.getState().multiSelect).toBeNull();
    expect(screen.queryByText(/Activate a system/i)).toBeNull();
    // Space fighters work the same.
    fireEvent.click(stack("fighters"));
    expect(onPick).toHaveBeenLastCalledWith("101|space|fighter", 1);
    // Right-click removes one.
    fireEvent.contextMenu(stack("landed"));
    expect(onPick).toHaveBeenLastCalledWith("201|jord|infantry", -1);
    expect(screen.queryByText(/Cap /)).toBeNull();
  });

  it("Ahk Ravin cargo: dragging a planet stack onto the destination fills the rows", () => {
    mocks.gameState = { ...mocks.gameState, activeSystem: null, tacticalStep: null };
    const onDrop = vi.fn();
    const onPick = vi.fn();
    act(() =>
      useAppStore.setState({
        effectMove: {
          faction: "sol",
          dests: { "201|jord|infantry": ["102"] },
          onDrop,
          onPick,
          lines: [],
        },
      }),
    );
    render(<Board />);
    grab("landed");
    expect(useUnitHand.getState().hand).toBeNull();
    drop("tile-102");
    expect(onDrop).toHaveBeenCalledWith([{ key: "201|jord|infantry", count: 2 }], "102");
    expect(onPick).not.toHaveBeenCalled();
    expect(useAppStore.getState().multiSelect).toBeNull();
    expect(screen.queryByText(/Cap /)).toBeNull();
  });

  it("Ahk Ravin cargo: a Ctrl selection made before the question opens does not break the drag", () => {
    mocks.gameState = { ...mocks.gameState, activeSystem: "201", tacticalStep: null };
    act(() =>
      useAppStore.setState({
        multiSelect: {
          fromPosition: "201",
          faction: "sol",
          items: { "gf|jord": { asyncId: "gf", fromZone: "jord", count: 2 } },
        },
      }),
    );
    const cargo: ActionCardInput = {
      key: "cargo",
      kind: "multi",
      label: "What the swapped ships take along",
      hint: "",
      min: 0,
      max: 2,
      options: [0, 1].map((i) => ({
        id: `201|jord|infantry|${i}>102`,
        value: `201|jord|infantry|${i}>102`,
        label: "Infantry I to Wellon",
        meta: {
          unit: "infantry",
          faction: "sol",
          player: "p1",
          color: "red",
          position: "201",
          planet: "jord",
          move: { unit: `201|jord|infantry|${i}`, from: "201", to: "102" },
        },
      })),
      cargo: {
        ships: [
          {
            position: "201",
            name: "Carrier I",
            destination: "102",
            destinationName: "Wellon",
            capacity: 4,
            groups: [
              {
                key: "201|jord|infantry",
                baseType: "infantry",
                name: "Infantry I",
                place: "Jord",
                count: 2,
                cost: 1,
              },
            ],
          },
        ],
      },
    } as unknown as ActionCardInput;
    function CargoHarness() {
      const [value, setValue] = useState<FormValue | undefined>([]);
      return (
        <>
          <UnitMovesField
            input={cargo as Extract<ActionCardInput, { kind: "multi" }>}
            moves={movesOf(cargo) ?? []}
            value={value}
            disabled={false}
            onChange={setValue}
          />
          <pre data-testid="cargo-value">{JSON.stringify(value)}</pre>
        </>
      );
    }
    render(
      <>
        <Board />
        <CargoHarness />
      </>,
    );
    grab("landed");
    drop("tile-102");
    expect(JSON.parse(screen.getByTestId("cargo-value").textContent ?? "[]")).toEqual([
      "201|jord|infantry|0>102",
      "201|jord|infantry|1>102",
    ]);
    expect(useAppStore.getState().multiSelect).toBeNull();
  });

  it("Ahk Ravin cargo: activation advice still shows for a unit the effect cannot take", () => {
    mocks.gameState = { ...mocks.gameState, activeSystem: null, tacticalStep: null };
    const onPick = vi.fn();
    act(() =>
      useAppStore.setState({
        effectMove: {
          faction: "sol",
          dests: { "201|jord|infantry": ["102"] },
          onDrop: vi.fn(),
          onPick,
          lines: [],
        },
      }),
    );
    render(<Board />);
    grab("carriers");
    expect(useAppStore.getState().notice?.text).toBe(ACTIVATE_FIRST_NOTICE);
    fireEvent.click(stack("carriers"), { ctrlKey: true });
    expect(useAppStore.getState().notice?.text).toBe(ACTIVATE_FIRST_NOTICE);
    expect(onPick).not.toHaveBeenCalled();
  });

  it("the hand never tilts more than 8 degrees", () => {
    expect(tiltFor(500)).toBe(8);
    expect(tiltFor(-500)).toBe(-8);
    expect(tiltFor(0)).toBe(0);
  });
});
