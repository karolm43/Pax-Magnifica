/*
 * SeatBoard speaker mark (T-0528): the first speaker's home seat carries the
 * word "Speaker" beside its hex and says so in its label; without a speaker
 * nobody is marked. Queried by ARIA role/label.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { SetupSlot } from "../useSetupStore";
import { SeatBoard } from "./SeatBoard";

function slot(seat: number, name: string): SetupSlot {
  return {
    name,
    color: "red",
    seat,
    factionId: "",
    controlType: "HUMAN",
    difficulty: null,
    personality: null,
  } as SetupSlot;
}

const SLOTS = [slot(0, "Anna"), slot(1, "Bob"), slot(2, "Cid")];

describe("SeatBoard", () => {
  it("marks exactly one seat as Speaker", () => {
    render(
      <SeatBoard
        slots={SLOTS}
        activeIndex={0}
        onPickSeat={() => undefined}
        speakerIndex={1}
      />,
    );

    expect(
      screen.getByRole("button", { name: /Seat 2: Bob.*Speaker/ }),
    ).toBeTruthy();
    expect(
      screen.queryByRole("button", { name: /Seat 1: Anna.*Speaker/ }),
    ).toBeNull();
    expect(screen.getAllByText("Speaker")).toHaveLength(1);
  });

  it("draws the milty tile layer on its ring cells (T-0536)", () => {
    render(
      <SeatBoard
        slots={SLOTS}
        activeIndex={0}
        onPickSeat={() => undefined}
        tileLayer={[
          { position: "101", tile: "zz42" },
          { position: "302", tile: "zz43" },
          { position: "318", tile: "zz44" },
        ]}
      />,
    );
    // Unknown tile ids fall back to their id text; the cells are labelled.
    expect(screen.getByRole("img", { name: "zz42 at 101" })).toHaveTextContent("zz42");
    const tile = screen.getByRole("img", { name: "zz42 at 101" });
    for (const seat of screen.getAllByRole("button")) {
      expect(seat.style.width).toBe(tile.style.width);
      expect(seat.style.height).toBe(tile.style.height);
    }
    expect(screen.getByRole("img", { name: "zz43 at 302" })).toBeTruthy();
    expect(screen.getByRole("img", { name: "zz44 at 318" })).toBeTruthy();
    // An unknown position is skipped, never thrown.
    render(
      <SeatBoard
        slots={SLOTS}
        activeIndex={0}
        onPickSeat={() => undefined}
        tileLayer={[{ position: "999", tile: "zz99" }]}
      />,
    );
    expect(screen.queryByText("zz99")).toBeNull();
  });

  it("milty corners key by real seat index mid-draft (attempt 2)", () => {
    const onPickSeat = vi.fn();
    render(
      <SeatBoard
        slots={SLOTS}
        activeIndex={0}
        onPickSeat={onPickSeat}
        speakerIndex={2}
        milty={{
          // Position 1 (home 301) taken by seat 3, position 3 by seat 1 —
          // out of order, with most corners still free.
          occupantsByCorner: [2, null, 0, null, null, null],
          pickableByCorner: [false, true, false, false, false, false],
        }}
      />,
    );
    const board = screen.getByRole("group", { name: "Seats around the galaxy" });

    // The speaker seat sits on home 301 (position 1), naming the real seat 3.
    const speaker = within(board).getByRole("button", {
      name: /Position 1 \(Speaker\), taken by seat 3 \(Cid\)/,
    });
    expect(speaker).toBeDisabled();
    expect(speaker.textContent).not.toContain("♛");
    expect(within(board).queryAllByText("♛")).toHaveLength(0);
    expect(within(board).getAllByText("Speaker")).toHaveLength(1);
    expect(speaker.getAttribute("aria-label")).toContain("Speaker");

    // Position 3 names seat 1 (index 0), and carries the active ring
    // because seat 1 is the active seat — real indices, not filtered ones.
    const third = within(board).getByRole("button", {
      name: /Position 3, taken by seat 1 \(Anna\)/,
    });
    expect(third).toBeDisabled();
    expect(third).toHaveAttribute("aria-pressed", "true");

    // Free + pickable corner is a "Pick position" button; free but not
    // pickable (not the acting seat's turn for positions) is disabled.
    const pick = within(board).getByRole("button", { name: /Pick position 2/ });
    expect(pick).not.toBeDisabled();
    fireEvent.click(pick);
    expect(onPickSeat).toHaveBeenCalledWith(1);
    const offTurn = within(board).getByRole("button", { name: /Position 4.*free — positions are picked/ });
    expect(offTurn).toBeDisabled();

    // No Random-maw titles anywhere in Milty mode.
    expect(board.textContent).not.toContain("click to swap");
    expect(board.textContent).not.toContain("click to sit here");
  });

  it("marks nobody as Speaker when the speaker is random (null)", () => {
    render(
      <SeatBoard
        slots={SLOTS}
        activeIndex={0}
        onPickSeat={() => undefined}
        speakerIndex={null}
      />,
    );

    expect(screen.queryAllByText("Speaker")).toHaveLength(0);
    expect(screen.queryByText("♛")).toBeNull();
    expect(screen.getByRole("button", { name: /Seat 2: Bob/ })).toBeTruthy();
  });
});
