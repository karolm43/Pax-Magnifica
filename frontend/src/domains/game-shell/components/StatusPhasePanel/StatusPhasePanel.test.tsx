import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { StatusObjectiveOption } from "@/entities/data/types";
import { ObjectiveRow } from "./StatusPhasePanel";

/**
 * An objective not coded for the content set (a PAX card with no logic) is inert: the backend
 * sends `manual: false`, so the row must not claim "confirm manually" (R67 §67.8).
 */
function option(over: Partial<StatusObjectiveOption> = {}): StatusObjectiveOption {
  return {
    key: "raise_fleet",
    progress: null,
    threshold: 0,
    ready: false,
    manual: false,
    spend: null,
    ...over,
  };
}

function show(value: StatusObjectiveOption) {
  return render(
    <ObjectiveRow
      name="Raise a Fleet"
      points={1}
      option={value}
      stage="orange"
      scored={false}
      busy={false}
      onScore={() => {}}
    />,
  );
}

describe("ObjectiveRow manual confirmation", () => {
  it("does not offer manual confirmation for an inert objective", () => {
    show(option());
    expect(screen.queryByText("confirm manually")).toBeNull();
    expect(screen.getByRole("button", { name: "Not yet" })).toBeDisabled();
  });

  it("still offers manual confirmation when the backend marks the objective manual", () => {
    show(option({ manual: true, threshold: 5 }));
    expect(screen.getByText("confirm manually")).toBeInTheDocument();
  });
});
