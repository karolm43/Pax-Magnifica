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
