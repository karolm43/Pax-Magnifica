import { useState } from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import type { ActionCardInput, FormValue } from "@/api/useActionCard";
import { useAppStore } from "@/state/appStore";
import { DecisionFields } from "./DecisionFields";
import { cargoUseLabel } from "./UnitMovesField";

vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ playerData: [], tiles: {} }),
}));

function Harness({
  inputs,
  initial,
}: {
  inputs: ActionCardInput[];
  initial?: Record<string, FormValue>;
}) {
  const [values, setValues] = useState<Record<string, FormValue>>(initial ?? {});
  return (
    <>
      <DecisionFields
        inputs={inputs}
        values={values}
        disabled={false}
        onChange={(key, next) => setValues((prev) => ({ ...prev, [key]: next }))}
      />
      <pre data-testid="values">{JSON.stringify(values)}</pre>
    </>
  );
}

const values = () =>
  JSON.parse(screen.getByTestId("values").textContent ?? "{}") as Record<string, string[]>;

/** ``offer_inputs.unit_moves``: 2 krążowniki w 102, cele 103 i 104 (jak Wing Transfer). */
const unit = (i: number, to: string) => ({
  id: `102|cruiser|${i}>${to}`,
  value: `102|cruiser|${i}>${to}`,
  label: `Cruiser to ${to}`,
  meta: {
    unit: "cruiser",
    faction: "argent",
    position: "102",
    move: { unit: `102|cruiser|${i}`, from: "102", to },
  },
});
const inputs: ActionCardInput[] = [
  {
    key: "moves",
    kind: "multi",
    label: "Move ships",
    hint: "Click a glowing system, choose units, then click the destination (or drag).",
    min: 0,
    max: 2,
    options: [unit(0, "103"), unit(0, "104"), unit(1, "103"), unit(1, "104")],
  },
];

const pick = () => useAppStore.getState().mapPick;
const reset = () =>
  act(() =>
    useAppStore.setState({
      effectMove: null,
      effectMoveDrag: null,
      multiSelect: null,
      mapPicks: [],
      mapPick: null,
    }),
  );

describe("UnitMovesField - ruch z efektu jak zwykły ruch", () => {
  afterEach(reset);

  it("klik w system -> wybór jednostek (+/Shift) -> klik w cel planuje ruch i rysuje linię", () => {
    render(<Harness inputs={inputs} />);
    // Żadnych slotów „Destination N” ani list systemów - świecą systemy na mapie.
    expect(screen.queryByText(/Destination/)).toBeNull();
    expect(pick()?.systems).toEqual(["102"]);
    expect(useAppStore.getState().effectMove?.dests).toEqual({ "102|cruiser": ["103", "104"] });

    act(() => pick()?.onPick("102", "system"));
    expect(pick()?.systems).toEqual(["102", "103", "104"]);
    // Cel bez wybranych jednostek - podpowiedź, nic się nie rusza.
    act(() => pick()?.onPick("103", "system"));
    expect(values().moves).toBeUndefined();
    expect(screen.getByRole("status")).toHaveTextContent(/Choose the units first/);

    // Shift+klik = wszystkie; wybór to zaznaczenie Ctrl na mapie (licznik na stosie).
    fireEvent.click(screen.getByRole("button", { name: /0 of 2 selected/ }), { shiftKey: true });
    expect(useAppStore.getState().multiSelect?.items["ca|space"]?.count).toBe(2);
    act(() => pick()?.onPick("103", "system"));
    expect(values().moves).toEqual(["102|cruiser|0>103", "102|cruiser|1>103"]);
    expect(useAppStore.getState().multiSelect).toBeNull();
    expect(useAppStore.getState().effectMove?.lines).toEqual([
      { from: "102", to: "103", count: 2 },
    ]);
  });

  it("ponowny klik w wybrany system odznacza go", () => {
    render(<Harness inputs={inputs} />);
    act(() => pick()?.onPick("102", "system"));
    expect(screen.getByRole("region", { name: /Units in/ })).toBeInTheDocument();
    act(() => pick()?.onPick("102", "system"));
    expect(screen.queryByRole("region", { name: /Units in/ })).toBeNull();
    expect(pick()?.systems).toEqual(["102"]);
  });

  it("Ctrl+klik na mapie wybiera system i jednostki; przeciągnięcie stosu/grupy też planuje ruch", () => {
    render(<Harness inputs={inputs} />);
    act(() =>
      useAppStore.getState().ctrlPickUnit({
        fromPosition: "102",
        faction: "argent",
        asyncId: "ca",
        fromZone: "space",
        max: 2,
      }),
    );
    expect(screen.getByRole("button", { name: /1 of 2 selected/ })).toBeInTheDocument();

    act(() => useAppStore.getState().effectMove?.onDrop([{ key: "102|cruiser", count: 2 }], "103"));
    expect(values().moves).toEqual(["102|cruiser|0>103", "102|cruiser|1>103"]);
    // Ten sam stos na inny cel: jednostki przechodzą, nie dublują się.
    act(() => useAppStore.getState().effectMove?.onDrop([{ key: "102|cruiser", count: 1 }], "104"));
    expect(values().moves).toEqual(["102|cruiser|1>103", "102|cruiser|0>104"]);

    fireEvent.contextMenu(screen.getAllByRole("button", { name: /1 of 1 selected/ })[0]);
    expect(values().moves).toHaveLength(1);
  });

  it("w trakcie przeciągania świecą cele przeciąganego stosu", () => {
    render(<Harness inputs={inputs} />);
    act(() => useAppStore.setState({ effectMoveDrag: "102|cruiser" }));
    expect(useAppStore.getState().moveRangeSources).toEqual(new Set(["103", "104"]));
  });
});

/** ``offer_inputs.unit_moves`` cargo mode: Engine sections for each ship, answers stay
 * ``"<position>|<zone>|<type>|<i>><destination>"``. */
type CargoTestGroup = {
  zone: string;
  bt: string;
  name: string;
  place: string;
  count: number;
  cost?: number;
};
type CargoTestShip = {
  position: string;
  name?: string;
  destination: string;
  destinationName: string;
  capacity: number;
  groups: CargoTestGroup[];
};
function cargoOption(ship: CargoTestShip, i: number, group: CargoTestGroup) {
  const planet = group.zone === "space" ? {} : { planet: group.zone };
  return {
    id: `${ship.position}|${group.zone}|${group.bt}|${i}>${ship.destination}`,
    value: `${ship.position}|${group.zone}|${group.bt}|${i}>${ship.destination}`,
    label: `${group.name} to ${ship.destinationName}`,
    meta: {
      unit: group.bt,
      faction: "crimson",
      player: "p1",
      color: "red",
      position: ship.position,
      ...planet,
      move: {
        unit: `${ship.position}|${group.zone}|${group.bt}|${i}`,
        from: ship.position,
        to: ship.destination,
      },
    },
  };
}
const cargoInputShips = (ships: CargoTestShip[]): ActionCardInput =>
  ({
    key: "cargo",
    kind: "multi",
    label: "What the swapped ships take along",
    hint: "Pick units in the rows, or click them on the map.",
    min: 0,
    max: ships.reduce((n, s) => n + s.groups.reduce((m, g) => m + g.count, 0), 0),
    options: ships.flatMap((ship) =>
      ship.groups.flatMap((group) =>
        Array.from({ length: group.count }, (_, i) => cargoOption(ship, i, group)),
      ),
    ),
    cargo: {
      ships: ships.map((ship) => ({
        position: ship.position,
        name: ship.name ?? "Carrier I",
        destination: ship.destination,
        destinationName: ship.destinationName,
        capacity: ship.capacity,
        groups: ship.groups.map((group) => ({
          key: `${ship.position}|${group.zone}|${group.bt}`,
          baseType: group.bt,
          name: group.name,
          place: group.place,
          count: group.count,
          cost: group.cost ?? 1,
        })),
      })),
    },
  }) as ActionCardInput;
const cargoInput = (groups: CargoTestGroup[], capacity = 4): ActionCardInput =>
  cargoInputShips([
    {
      position: "302",
      name: "Carrier I",
      destination: "tr",
      destinationName: "Ahk Creuxx - Rebellion",
      capacity,
      groups,
    },
  ]);

const userGroups: CargoTestGroup[] = [
  { zone: "space", bt: "fighter", name: "Fighter I", place: "Space area", count: 2 },
  { zone: "corneeq", bt: "infantry", name: "Infantry I", place: "Corneeq", count: 1 },
  { zone: "resculon", bt: "infantry", name: "Infantry I", place: "Resculon", count: 1 },
];

describe("UnitMovesField - Ahk Ravin cargo", () => {
  afterEach(reset);

  it("shows a section per ship with a hold and rows with their place, no destination to pick", () => {
    render(<Harness inputs={[cargoInput(userGroups)]} />);
    expect(
      screen.getByText("Carrier I goes to Ahk Creuxx - Rebellion. Take along (0 of 4):"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Fighter I (Space area): 0 of 2 selected" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Infantry I (Corneeq): 0 of 1 selected" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Infantry I (Resculon): 0 of 1 selected" })).toBeInTheDocument();
    expect(screen.queryByText(/destination/i)).toBeNull();
    expect(screen.queryByText(/Activate a system/i)).toBeNull();
    expect(useAppStore.getState().effectMove).toMatchObject({
      faction: "crimson",
      dests: {
        "302|space|fighter": ["tr"],
        "302|corneeq|infantry": ["tr"],
        "302|resculon|infantry": ["tr"],
      },
    });
    const effect = useAppStore.getState().effectMove;
    expect(effect?.onPick).toBeTypeOf("function");
    expect(effect?.onDrop).toBeTypeOf("function");
    expect(useAppStore.getState().mapPick).toBeNull();
    act(() => effect?.onPick?.("302|space|fighter", 1));
    expect(values().cargo).toEqual(["302|space|fighter|0>tr"]);
    act(() =>
      effect?.onDrop(
        [
          { key: "302|space|fighter", count: 1 },
          { key: "302|corneeq|infantry", count: 1 },
        ],
        "tr",
      ),
    );
    expect(values().cargo).toEqual([
      "302|space|fighter|0>tr",
      "302|space|fighter|1>tr",
      "302|corneeq|infantry|0>tr",
    ]);
    act(() => effect?.onPick?.("302|space|fighter", -1));
    expect(values().cargo).toEqual([
      "302|space|fighter|0>tr",
      "302|corneeq|infantry|0>tr",
    ]);
  });

  it("carries units for two ships with holds, in both directions", () => {
    const input = cargoInputShips([
      {
        position: "302",
        name: "Carrier I",
        destination: "tr",
        destinationName: "Ahk Creuxx - Rebellion",
        capacity: 4,
        groups: [
          { zone: "space", bt: "fighter", name: "Fighter I", place: "Space area", count: 2 },
        ],
      },
      {
        position: "tr",
        name: "Carrier I",
        destination: "302",
        destinationName: "Corneeq/Resculon",
        capacity: 2,
        groups: [
          { zone: "space", bt: "fighter", name: "Fighter I", place: "Space area", count: 1 },
          { zone: "ahkcreuxx", bt: "infantry", name: "Infantry I", place: "Ahk Creuxx", count: 1 },
        ],
      },
    ]);
    render(<Harness inputs={[input]} />);
    expect(
      screen.getByText("Carrier I goes to Ahk Creuxx - Rebellion. Take along (0 of 4):"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Carrier I goes to Corneeq/Resculon. Take along (0 of 2):"),
    ).toBeInTheDocument();
    const effect = useAppStore.getState().effectMove;
    act(() => effect?.onPick?.("302|space|fighter", 1));
    act(() => effect?.onPick?.("tr|space|fighter", 1));
    act(() => effect?.onDrop([{ key: "tr|ahkcreuxx|infantry", count: 1 }], "302"));
    expect(values().cargo).toEqual([
      "302|space|fighter|0>tr",
      "tr|space|fighter|0>302",
      "tr|ahkcreuxx|infantry|0>302",
    ]);
    // Dropping on the wrong direction does nothing.
    act(() => effect?.onDrop([{ key: "302|space|fighter", count: 1 }], "302"));
    expect(values().cargo).toHaveLength(3);
    expect(
      screen.getByText("Carrier I goes to Ahk Creuxx - Rebellion. Take along (1 of 4):"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Carrier I goes to Corneeq/Resculon. Take along (2 of 2):"),
    ).toBeInTheDocument();
  });

  it("keeps only chosen units still offered, in the field and in the button label", () => {
    const one = cargoInput([{ zone: "space", bt: "fighter", name: "Fighter I", place: "Space area", count: 1 }]);
    const initial = render(
      <Harness
        inputs={[one]}
        initial={{ cargo: ["302|space|fighter|0>tr", "302|space|fighter|1>tr"] }}
      />,
    );
    expect(values().cargo).toEqual(["302|space|fighter|0>tr"]);
    expect(screen.getByRole("button", { name: "Fighter I (Space area): 1 of 1 selected" })).toBeInTheDocument();
    expect(cargoUseLabel([one], { cargo: ["302|space|fighter|1>tr"] })).toBe("Swap without cargo");
    expect(
      cargoUseLabel([one], { cargo: ["302|space|fighter|0>tr", "302|space|fighter|1>tr"] }),
    ).toBe("Swap and take 1 unit");
    initial.unmount();
    const two = cargoInput([{ zone: "space", bt: "fighter", name: "Fighter I", place: "Space area", count: 2 }]);
    const view = render(<Harness inputs={[two]} />);
    fireEvent.click(screen.getByRole("button", { name: "Fighter I (Space area): 0 of 2 selected" }));
    fireEvent.click(screen.getByRole("button", { name: "Fighter I (Space area): 1 of 2 selected" }));
    expect(values().cargo).toHaveLength(2);
    view.rerender(<Harness inputs={[one]} />);
    expect(values().cargo).toEqual(["302|space|fighter|0>tr"]);
    expect(screen.getByRole("button", { name: "Fighter I (Space area): 1 of 1 selected" })).toBeInTheDocument();
    fireEvent.contextMenu(screen.getByRole("button", { name: "Fighter I (Space area): 1 of 1 selected" }));
    expect(values().cargo).toEqual([]);
  });

  it("fills the rows by clicks and shows the engine's capacity and full reason", () => {
    render(
      <Harness
        inputs={[cargoInput([...userGroups, { zone: "ahkcreuxx", bt: "mech", name: "Mech I", place: "Ahk Creuxx", count: 1, cost: 2 }])]}
      />,
    );
    const fighter = screen.getByRole("button", { name: "Fighter I (Space area): 0 of 2 selected" });
    fireEvent.click(fighter);
    fireEvent.click(fighter);
    fireEvent.click(screen.getByRole("button", { name: "Infantry I (Corneeq): 0 of 1 selected" }));
    expect(values().cargo).toEqual([
      "302|space|fighter|0>tr",
      "302|space|fighter|1>tr",
      "302|corneeq|infantry|0>tr",
    ]);
    expect(
      screen.getByText("Carrier I goes to Ahk Creuxx - Rebellion. Take along (3 of 4):"),
    ).toBeInTheDocument();
    // Mech costs 2 capacity (from the engine): 1 left is not enough - the plus is off with the reason.
    expect(screen.getByText(/Not enough room on Carrier I for Mech I \(3 of 4 used\)\./)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Mech I (Ahk Creuxx): 0 of 1 selected" }));
    expect(values().cargo).toHaveLength(3);
    // The last infantry fits; the hold is full and the remaining click does nothing.
    fireEvent.click(screen.getByRole("button", { name: "Infantry I (Resculon): 0 of 1 selected" }));
    expect(values().cargo).toHaveLength(4);
    expect(
      screen.getByText("Carrier I goes to Ahk Creuxx - Rebellion. Take along (4 of 4):"),
    ).toBeInTheDocument();
    expect(screen.getByText("Carrier I is full (4 of 4).")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Mech I (Ahk Creuxx): 0 of 1 selected" }));
    expect(values().cargo).toHaveLength(4);
  });

  it("the button label says what happens with the chosen units", () => {
    const input = cargoInput(userGroups);
    expect(cargoUseLabel([input], {})).toBe("Swap without cargo");
    expect(cargoUseLabel([input], { cargo: [] })).toBe("Swap without cargo");
    expect(
      cargoUseLabel([input], { cargo: ["302|space|fighter|0>tr", "302|space|fighter|1>tr", "302|corneeq|infantry|0>tr"] }),
    ).toBe("Swap and take 3 units");
    expect(cargoUseLabel([input], { cargo: ["302|space|fighter|0>tr"] })).toBe("Swap and take 1 unit");
  });
});
