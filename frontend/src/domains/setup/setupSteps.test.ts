/*
 * Setup wizard step sequence: the lobby no longer offers a starting-tech chooser
 * (T-0595/T-0624), so the step text and shape carry no tech field.
 */
import { describe, expect, it } from "vitest";
import { SETUP_STEPS, insertStep, type SetupStepDef } from "./setupSteps";

describe("SETUP_STEPS", () => {
  it("lists the three steps with the faction step labelled without technologies", () => {
    expect(SETUP_STEPS.map((step) => [step.id, step.order, step.label])).toEqual([
      ["players", 1, "Players & map"],
      ["faction", 2, "Faction"],
      ["seat-color", 3, "Color"],
    ]);
  });
});

describe("insertStep", () => {
  it("inserts a step at the target index and renumbers order without touching ids/labels", () => {
    const draft: SetupStepDef = { id: "faction", order: 99, label: "Draft" };
    const result = insertStep(SETUP_STEPS, draft, 1);
    expect(result.map((step) => [step.id, step.order, step.label])).toEqual([
      ["players", 1, "Players & map"],
      ["faction", 2, "Draft"],
      ["faction", 3, "Faction"],
      ["seat-color", 4, "Color"],
    ]);
  });

  it("clamps the target index and returns a new array without mutating the input", () => {
    const input = [...SETUP_STEPS];
    const extra: SetupStepDef = { id: "seat-color", order: 0, label: "Extra" };
    expect(insertStep(input, extra, 999).at(-1)).toEqual({ ...extra, order: 4 });
    expect(insertStep(input, extra, -5)[0]).toEqual({ ...extra, order: 1 });
    expect(input).toEqual(SETUP_STEPS);
  });
});
