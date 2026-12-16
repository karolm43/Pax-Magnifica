import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { FactionLore } from "./FactionBackdrop";

vi.mock("@/shared/motion/motionPolicy", () => ({
  prefersReducedMotion: () => false,
}));

const BENTOR_FACTION: FactionInfo = {
  id: "bentor",
  name: "Bentor Conglomerate",
  source: "ds",
  home_system: "d07",
  home_planets: ["benc", "hau"],
  starting_fleet: null,
  preferred_colours: [],
  starting_tech_options: [],
  starting_tech_amount: 0,
  starting_tech: [],
  abilities: [],
  faction_tech: [],
  leaders: ["bentoragent", "bentorcommander", "bentorhero"],
  units: [],
  promissory_notes: [],
  commodities: 2,
  complexity: "Low",
  breakthrough: null,
  starting_units: [],
};

describe("FactionLore — Bentor paywall blur & unlock", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    if (typeof ResizeObserver === "undefined") {
      vi.stubGlobal(
        "ResizeObserver",
        class {
          observe() {}
          disconnect() {}
        },
      );
    }
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("blurs redacted Bentor paragraphs initially and reveals them when Unlock is clicked", () => {
    const { container } = render(<FactionLore faction={BENTOR_FACTION} />);

    expect(
      screen.getByText(/last free intelligence report-preview this galactic cycle/i),
    ).toBeInTheDocument();

    const lockedSpans = container.querySelectorAll('[data-redacted="true"]');
    expect(lockedSpans.length).toBeGreaterThanOrEqual(4);

    const unlockBtn = screen.getByRole("button", { name: "Unlock" });
    fireEvent.click(unlockBtn);

    expect(screen.getByRole("button", { name: "Authorizing…" })).toBeDisabled();

    act(() => {
      vi.advanceTimersByTime(800);
    });

    expect(container.querySelectorAll('[data-redacted="true"]').length).toBe(0);
    expect(container.querySelectorAll('[data-redacted="false"]').length).toBe(lockedSpans.length);
    expect(screen.getByText(/Subscriber clearance active/i)).toBeInTheDocument();

    const lockBtn = screen.getByRole("button", { name: "Lock preview" });
    fireEvent.click(lockBtn);
    expect(container.querySelectorAll('[data-redacted="true"]').length).toBe(lockedSpans.length);
  });
});
