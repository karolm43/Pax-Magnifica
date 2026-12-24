import { useState } from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  buildActionCardParams,
  type ActionCardInput,
  type FormValue,
} from "@/api/useActionCard";
import { useAppStore, type MapPick } from "@/state/appStore";
import { DecisionFields } from "./DecisionFields";

vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ playerData: [], tiles: {} }),
}));

/** Al'raith Ix Ianovar: two ingress tokens, two gravity rifts (systems clicked on the map). */
const input: ActionCardInput = {
  key: "pairs",
  kind: "pairs",
  label: "Move ingress tokens into gravity rifts",
  hint: "",
  min: 0,
  max: 2,
  sourceLabel: "Ingress token",
  targetLabel: "Gravity rift",
  sources: [
    { id: "306", value: "306", label: "Ingress token in system 306", meta: { position: "306" } },
    { id: "307", value: "307", label: "Ingress token in system 307", meta: { position: "307" } },
  ],
  targets: [
    { id: "101", value: "101", label: "Gravity rift in system 101", meta: { position: "101" } },
    { id: "102", value: "102", label: "Gravity rift in system 102", meta: { position: "102" } },
  ],
};

function Harness({ form = input }: { form?: ActionCardInput } = {}) {
  const [values, setValues] = useState<Record<string, FormValue>>({});
  const { params, ready } = buildActionCardParams([form], values);
  return (
    <>
      <DecisionFields
        inputs={[form]}
        values={values}
        disabled={false}
        onChange={(key, next) => setValues((prev) => ({ ...prev, [key]: next }))}
      />
      <pre data-testid="params">{JSON.stringify(params)}</pre>
      <pre data-testid="ready">{String(ready)}</pre>
    </>
  );
}

const pick = (): MapPick | null => useAppStore.getState().mapPick;
const mapClick = (id: string, kind: "system" | "planet" = "system") =>
  act(() => pick()?.onPick(id, kind));

/** Transit Diodes: one stack of two ground forces (chips, not a map object) and one planet. */
const stackInput: ActionCardInput = {
  key: "moves",
  kind: "pairs",
  label: "Move up to 4 of your ground forces onto planets you control",
  hint: "",
  min: 1,
  max: 4,
  sourceLabel: "Ground force",
  targetLabel: "Your planet",
  distinctTargets: false,
  sources: [
    {
      id: "101|a|infantry",
      value: "101|a|infantry",
      label: "Infantry on Ares (101) x2",
      meta: { zone: "a", baseType: "infantry", count: 2 },
    },
  ],
  targets: [
    { id: "102|b", value: "102|b", label: "B (102)", meta: { planet: "b", position: "102" } },
  ],
};

/** Mercer-like: two different free sources on ONE planet; the click must not take the first. */
const splitInput: ActionCardInput = {
  key: "places",
  kind: "pairs",
  label: "Place up to 2 ground forces",
  hint: "",
  min: 0,
  max: 2,
  sourceLabel: "Ground force",
  targetLabel: "Your planet",
  distinctTargets: false,
  sources: [
    {
      id: "101|a|infantry|0",
      value: "101|a|infantry|0",
      label: "Infantry on Ares (101)",
      meta: { unit: "infantry", position: "101", planet: "a" },
    },
    {
      id: "101|a|mech|0",
      value: "101|a|mech|0",
      label: "Mech on Ares (101)",
      meta: { unit: "mech", position: "101", planet: "a" },
    },
  ],
  targets: [
    { id: "b", value: "b", label: "B", meta: { planet: "b", position: "102" } },
  ],
};

describe("PairsField - take X, put it in Y", () => {
  afterEach(() => act(() => useAppStore.setState({ mapPicks: [], mapPick: null })));

  it("picks on the map (never a list), step by step: sources, then targets, then the next source", () => {
    render(<Harness />);
    expect(pick()?.systems).toEqual(["306", "307"]); // unused sources glow
    // Systems are picked ONLY on the map - no chips for them (AGENTS.md).
    expect(screen.queryByRole("button", { name: /Ingress token in system/ })).toBeNull();
    expect(screen.getByText("Click a glowing system")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Pick an ingress token to move");
    mapClick("306");
    expect(pick()?.systems).toEqual(["101", "102"]); // now only the rifts glow
    expect(screen.getByRole("status")).toHaveTextContent("Place it in a gravity rift");
    mapClick("101");
    expect(screen.getByRole("button", { name: "Remove 306 to 101" })).toBeInTheDocument();
    expect(screen.getByTestId("params")).toHaveTextContent('"pairs":["306>101"]');
    expect(screen.getByTestId("ready")).toHaveTextContent("true");
    // Next step: only the unused token is still offered.
    expect(pick()?.systems).toEqual(["307"]);
    expect(screen.getByRole("status")).toHaveTextContent("Pick an ingress token to move");
  });

  it("a source without a target keeps the form incomplete", () => {
    render(<Harness />);
    mapClick("306");
    expect(screen.getByTestId("ready")).toHaveTextContent("false");
    expect(screen.getByTestId("params")).toHaveTextContent('"pairs":[]');
  });

  it("a used rift is not offered again (distinct targets)", () => {
    render(<Harness />);
    mapClick("306");
    mapClick("101");
    mapClick("307");
    expect(pick()?.systems).toEqual(["102"]); // 101 already holds a token
  });

  it("cancels a started pair with Esc", () => {
    render(<Harness />);
    mapClick("306");
    fireEvent.keyDown(screen.getByRole("status"), { key: "Escape" });
    expect(screen.getByTestId("ready")).toHaveTextContent("true");
    expect(pick()?.systems).toEqual(["306", "307"]);
  });

  it("removes a finished pair and returns both sides to the picks", () => {
    render(<Harness />);
    mapClick("306");
    mapClick("101");
    fireEvent.click(screen.getByRole("button", { name: "Remove 306 to 101" }));
    expect(screen.queryByRole("button", { name: "Remove 306 to 101" })).toBeNull();
    expect(screen.getByTestId("params")).toHaveTextContent('"pairs":[]');
    expect(pick()?.systems).toEqual(["306", "307"]);
  });

  it("counts moved pairs and stops at max", () => {
    render(<Harness />);
    mapClick("306");
    mapClick("101");
    mapClick("307");
    mapClick("102");
    expect(screen.getByText("2 / 2 moved")).toBeInTheDocument();
    expect(screen.getByTestId("params")).toHaveTextContent('"pairs":["306>101","307>102"]');
    expect(pick()).toBeNull(); // nothing left to pick
  });

  it("lets one stack source be used up to its count (Transit Diodes), to the same planet", () => {
    render(<Harness form={stackInput} />);
    // A unit stack has no map object of its own - it is a chip (several stacks share a system).
    const chip = () => screen.getByRole("button", { name: /^Infantry on Ares/ });
    fireEvent.click(chip());
    expect(screen.getByRole("status")).toHaveTextContent("Place it on your planet");
    expect(pick()?.planets).toEqual(["b"]);
    mapClick("b", "planet");
    expect(screen.getByText("1 / 4 moved")).toBeInTheDocument();
    // One item left in the stack: the same source is still offered.
    fireEvent.click(chip());
    expect(screen.getByRole("status")).toHaveTextContent("Place it on your planet");
    expect(pick()?.planets).toEqual(["b"]);
    mapClick("b", "planet"); // distinctTargets: false - the same planet again
    expect(screen.getByTestId("params")).toHaveTextContent(
      '"moves":["101|a|infantry>102|b","101|a|infantry>102|b"]',
    );
    expect(screen.getByTestId("ready")).toHaveTextContent("true");
    // The stack is empty now: no more offers from it.
    expect(screen.queryByRole("button", { name: /^Infantry on Ares/ })).toBeNull();
  });

  it("asks WHICH source when several share one map spot (never takes the first)", () => {
    render(<Harness form={splitInput} />);
    mapClick("a", "planet");
    // Nothing picked yet; a chooser lists just the units in that spot.
    expect(screen.getByRole("region", { name: "Which ground force?" })).toBeInTheDocument();
    expect(screen.getByTestId("params")).toHaveTextContent('"places":[]');
    expect(pick()?.planets).toEqual(["a"]); // still waiting for the source
    fireEvent.click(screen.getByRole("button", { name: /Mech/ }));
    expect(screen.getByRole("status")).toHaveTextContent("Place it on your planet");
    expect(pick()?.planets).toEqual(["b"]); // now the source is chosen, targets glow
    mapClick("b", "planet");
    expect(screen.getByTestId("params")).toHaveTextContent('"places":["101|a|mech|0>b"]');
    expect(screen.getByTestId("ready")).toHaveTextContent("true");
  });
});
