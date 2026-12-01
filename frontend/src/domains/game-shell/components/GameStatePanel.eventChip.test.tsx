import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { GalacticEventChip } from "./GameStatePanel";

describe("Active galactic event chip (R_status_phase notes/1.2)", () => {
  it("labels the event with its readable name", () => {
    render(<GalacticEventChip event="wild_wild_galaxy" />);
    const chip = screen.getByRole("note");
    expect(chip).toHaveAccessibleName("Active galactic event: Wild Wild Galaxy");
    expect(screen.getByText("Galactic event")).toBeInTheDocument();
    expect(screen.getByText("Wild Wild Galaxy")).toBeInTheDocument();
  });
});
