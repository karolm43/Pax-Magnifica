import { useState } from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import type { ActionCardInput, FormValue } from "@/api/useActionCard";
import { useAppStore, type MapPick } from "@/state/appStore";
import { DecisionFields } from "./DecisionFields";

// Cztery systemy jako cele mapy (ta sama plansza w każdym teście).
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({
    playerData: [],
    tiles: {
      "101": { planets: {} },
      "102": { planets: {} },
      "103": { planets: {} },
      "104": { planets: {} },
    },
  }),
}));

function Harness({ inputs }: { inputs: ActionCardInput[] }) {
  const [values, setValues] = useState<Record<string, FormValue>>({});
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
  JSON.parse(screen.getByTestId("values").textContent ?? "{}") as Record<string, unknown>;
const pick = (): MapPick | null => useAppStore.getState().mapPick;
const mapClick = (id: string) => act(() => pick()?.onPick(id, "system"));

/** Multi system field: ``max`` picks on the map (2 by default). */
const field = (key: string, label: string, systems: string[], max = 2): ActionCardInput => ({
  key,
  kind: "multi",
  label,
  hint: "",
  min: 0,
  max,
  options: systems.map((id) => ({ id, value: id, label: `System ${id}` })),
});

const twoFields = (): ActionCardInput[] => [
  field("a", "Ingress tokens", ["101", "102"]),
  field("b", "Gravity rifts", ["103", "104"]),
];

describe("DecisionFields - the map stays on the field being filled", () => {
  afterEach(() => act(() => useAppStore.setState({ mapPicks: [], mapPick: null })));

  it("a multi field keeps the map until it is full, then hands it to the next field", () => {
    render(<Harness inputs={twoFields()} />);
    expect(pick()?.systems).toEqual(["101", "102"]);

    // 1st pick in A: A is still filling, so it keeps the map.
    mapClick("101");
    expect(values()).toEqual({ a: ["101"] });
    expect(pick()?.systems).toEqual(["101", "102"]);

    // 2nd pick fills A: the map moves to B.
    mapClick("102");
    expect(values()).toEqual({ a: ["101", "102"] });
    expect(pick()?.systems).toEqual(["103", "104"]);

    // 1st pick in B: B stays active.
    mapClick("103");
    expect(values()).toEqual({ a: ["101", "102"], b: ["103"] });
    expect(pick()?.systems).toEqual(["103", "104"]);

    // 2nd pick fills B: the map stays on B (all full, never back to the first field).
    mapClick("104");
    expect(values()).toEqual({ a: ["101", "102"], b: ["103", "104"] });
    expect(pick()?.systems).toEqual(["103", "104"]);
  });

  it("an inactive map field offers 'Pick on map' and moves the selection there", () => {
    render(<Harness inputs={twoFields()} />);
    mapClick("101");
    mapClick("102"); // A full -> B active
    expect(pick()?.systems).toEqual(["103", "104"]);

    fireEvent.click(screen.getByRole("button", { name: /Pick Ingress tokens on the map/ }));
    expect(pick()?.systems).toEqual(["101", "102"]);

    // Back on A: a map click lands in A and changes its answer.
    mapClick("101");
    expect(values()).toEqual({ a: ["102"] });
    expect(pick()?.systems).toEqual(["101", "102"]);
  });
});
