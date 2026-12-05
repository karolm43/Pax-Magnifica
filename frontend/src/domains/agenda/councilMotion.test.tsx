import { describe, expect, it, vi } from "vitest";
import { newFlights } from "./councilMotion";
import { agenda } from "./agendaOverlayHarness";

vi.stubGlobal("CSS", { escape: (s: string) => s });

const lookOf = (id: string) => ({ name: id, rgb: "1 2 3", faction: null });
const before = { ballot: "1:absol_abolishment", votes: {}, laws: [] as string[] };
const voted = { p2: { outcome: "for", votes: 6, planets: ["mr"] } };

describe("what travels through the chamber", () => {
  it("sends a new vote from its seat to its outcome, once", () => {
    const flights = newFlights(before, agenda({ votes: voted }), lookOf);
    expect(flights).toHaveLength(1);
    expect(flights[0]).toMatchObject({
      from: '[data-seat="p2"]',
      to: '[data-outcome="for"]',
      text: "6",
    });
    expect(newFlights({ ...before, votes: { p2: 6 } }, agenda({ votes: voted }), lookOf)).toEqual([]);
  });

  it("sends no vote when another agenda came up in between", () => {
    expect(newFlights({ ...before, ballot: "1:other" }, agenda({ votes: voted }), lookOf)).toEqual([]);
  });

  it("sends a new law from the card to the laws in play", () => {
    const next = agenda({ step: "RESOLVED", lawsInPlay: { absol_abolishment: "for" } as never });
    expect(newFlights(before, next, lookOf)).toEqual([
      expect.objectContaining({ from: "[data-agenda-card]", to: "[data-laws]" }),
    ]);
  });
});
