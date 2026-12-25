import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Leader } from "@/entities/data/types";
import { Leaders } from "./Leaders";

vi.mock("@/entities/lookup/leaders", () => ({
  getLeaderById: (id: string) => ({ id, name: `Name ${id}`, source: "base" }),
}));
vi.mock("@/domains/cards/components/LeaderDetailsCard", () => ({
  LeaderDetailsCard: () => null,
}));

const leader = (id: string, type: string, alliance = false): Leader => ({
  id,
  type,
  tgCount: 0,
  exhausted: false,
  locked: false,
  active: false,
  alliance,
});

describe("Leaders compact grid", () => {
  // More than five leaders switches to the compact grid, which has no caption,
  // so the alliance marker must survive there too (T-0094).
  const six = [
    leader("a1", "agent"),
    leader("a2", "agent"),
    leader("a3", "agent"),
    leader("c1", "commander"),
    leader("h1", "hero"),
    leader("borrowed", "commander", true),
  ];

  it("names a borrowed commander as alliance", () => {
    render(<Leaders leaders={six} />);
    expect(
      screen.getByRole("button", { name: "Name borrowed · alliance" }),
    ).toBeInTheDocument();
  });

  it("does not mark the player's own leaders", () => {
    render(<Leaders leaders={six} />);
    expect(screen.getByRole("button", { name: "Name c1" })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /alliance/ })).toHaveLength(1);
  });
});

describe("Leader rows (T-0925)", () => {
  /**
   * The words in the order of the markup, which is not the order they are read in: the caption runs from right to left
   * and wraps (`Leader.module.css`), so the first word always has its place and the last one gives way first. That it
   * looks so - one line, the state whole - is checked in the browser, `e2e/under-the-map.e2e.ts`.
   */
  const words = () => [...document.querySelectorAll("em > span")].map((word) => word.textContent);

  it.each(["exhausted", "locked", "purged"])("puts the state %s first in the markup, before the alliance and the rank", (state) => {
    render(<Leaders leaders={[{ ...leader("c1", "commander", true), [state]: true }]} />);
    expect(words()).toEqual([state, "alliance · ", "commander · "]);
    expect(screen.getByRole("button", { name: `Name c1 commander · alliance · ${state}` })).toBeInTheDocument();
  });

  it("says the rank alone when there is no state", () => {
    render(<Leaders leaders={[leader("a1", "agent")]} />);
    expect(words()).toEqual(["agent"]);
    expect(screen.getByRole("button", { name: "Name a1 agent" })).toBeInTheDocument();
  });
});
