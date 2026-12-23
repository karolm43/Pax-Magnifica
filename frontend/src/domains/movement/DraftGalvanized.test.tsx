import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { useAppStore } from "@/state/appStore";
import { DraftGalvanized } from "./DraftGalvanized";
import { draftAsLeg, legRequest } from "./flightPlan";
import type { MoveRouteData, PickTarget } from "./routeTypes";

const route = {
  active: "103",
  route: ["102", "103"],
  reason: "",
  alternatives: [],
  waypoints: [],
  ships: [
    {
      baseType: "cruiser",
      count: 3,
      galvanized: 1,
      capacity: 0,
      reachable: true,
      alone: true,
      withShips: [],
      bonusOptions: [],
      bonusMax: 1,
      reason: "",
    },
  ],
  cargo: [],
  riftNodes: [],
  riftRolls: true,
  bonuses: [],
} as MoveRouteData;

const cruiser: PickTarget = {
  kind: "ship",
  position: "102",
  zone: "space",
  baseType: "cruiser",
  max: 3,
};

const request = () => legRequest(draftAsLeg(useAppStore.getState().moveDraft!, "leg")!, {
    gravityDrive: false,
    tempesta: false,
    imperator: false,
  }).ships;

describe("DraftGalvanized (RULES.md 62.27)", () => {
  beforeEach(() => {
    useAppStore.getState().openMoveDraft("102", "bastion");
    useAppStore.getState().setMoveDraftRoute(route);
  });

  it("the player chooses whether the galvanized ship moves, and the request says so", () => {
    useAppStore.getState().bumpDraftPick(cruiser, 1);
    render(<DraftGalvanized unitName={() => "Cruiser"} />);
    expect(request()).toEqual([{ baseType: "cruiser", count: 1, galvanized: 0 }]);
    fireEvent.click(screen.getByRole("button", { name: "More Galvanized Cruiser" }));
    expect(request()).toEqual([{ baseType: "cruiser", count: 1, galvanized: 1 }]);
    // Picking one more ship keeps the choice.
    useAppStore.getState().bumpDraftPick(cruiser, 1);
    expect(request()).toEqual([{ baseType: "cruiser", count: 2, galvanized: 1 }]);
  });

  it("asks nothing when the whole stack moves", () => {
    useAppStore.getState().bumpDraftPick(cruiser, 3);
    const { container } = render(<DraftGalvanized unitName={() => "Cruiser"} />);
    expect(container.innerHTML).toBe("");
    expect(request()).toEqual([{ baseType: "cruiser", count: 3, galvanized: 1 }]);
  });
});
