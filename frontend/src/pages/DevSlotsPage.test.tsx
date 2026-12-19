import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { WINDOW_SLOTS } from "@/shared/layout/windowSlots";
import { DevSlotsPage } from "./DevSlotsPage";

function renderPage(query = "") {
  return render(
    <MemoryRouter initialEntries={[`/dev/slots${query}`]}>
      <DevSlotsPage />
    </MemoryRouter>,
  );
}

describe("/dev/slots", () => {
  it("renders one region per WINDOW_SLOTS id, each carrying its slot marker", () => {
    renderPage();
    for (const slot of WINDOW_SLOTS) {
      const region = screen.getByRole("region", { name: slot });
      expect(region).toHaveAttribute("data-window-slot", slot);
    }
    expect(screen.getAllByRole("region")).toHaveLength(WINDOW_SLOTS.length);
    expect(
      screen.queryByRole("complementary", { name: "Activity rail placeholder" }),
    ).toBeNull();
    expect(
      screen.queryByRole("status", { name: "Reaction banner placeholder" }),
    ).toBeNull();
  });

  it("adds the banner and Activity rail reservations on request", () => {
    renderPage("?banner=1&activity=1");
    expect(
      screen.getByRole("status", { name: "Reaction banner placeholder" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("complementary", { name: "Activity rail placeholder" }),
    ).toBeInTheDocument();
    for (const slot of WINDOW_SLOTS) {
      expect(screen.getByRole("region", { name: slot })).toBeInTheDocument();
    }
  });
});
