/*
 * SeatBoard speaker mark (T-0528): the first speaker's home seat carries a
 * crown and says so in its label; without a speaker nobody is crowned.
 * Queried by ARIA role/label.
 */
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { SetupSlot } from "../useSetupStore";
import { SeatBoard } from "./SeatBoard";

function slot(seat: number, name: string): SetupSlot {
  return {
    name,
    color: "red",
    seat,
    factionId: "",
    startingTech: [],
    controlType: "HUMAN",
    difficulty: null,
    personality: null,
  } as SetupSlot;
}

const SLOTS = [slot(0, "Anna"), slot(1, "Bob")];

describe("SeatBoard", () => {
  it("marks the speaker's seat with a crown and a Speaker label", () => {
    render(
      <SeatBoard
        slots={SLOTS}
        activeIndex={0}
        onPickSeat={() => undefined}
        speakerIndex={1}
      />,
    );

    expect(screen.getByText("♛")).toBeTruthy();
    expect(
      screen.getByRole("button", { name: /Seat 2: Bob.*Speaker/ }),
    ).toBeTruthy();
    expect(
      screen.queryByRole("button", { name: /Seat 1: Anna.*Speaker/ }),
    ).toBeNull();
  });

  it("crowns nobody when the speaker is random (null)", () => {
    render(
      <SeatBoard
        slots={SLOTS}
        activeIndex={0}
        onPickSeat={() => undefined}
        speakerIndex={null}
      />,
    );

    expect(screen.queryByText("♛")).toBeNull();
    expect(screen.getByRole("button", { name: /Seat 2: Bob/ })).toBeTruthy();
  });
});
