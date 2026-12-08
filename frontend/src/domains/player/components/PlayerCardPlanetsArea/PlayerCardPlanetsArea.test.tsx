import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { PseudoPlanet } from "@/entities/data/types";
import { PlayerCardPlanetsArea } from "./PlayerCardPlanetsArea";

// The rack: what matters here is which cards it deals. The card itself has its own
// tests (`shared/ui/PlanetCard`), so the stub prints the id, live values and state.
vi.mock("../PlanetCard", () => ({
  PlanetCard: ({
    planetId,
    isExhausted,
    values,
  }: {
    planetId: string;
    isExhausted?: boolean;
    values?: { resources?: number; influence: number };
  }) => (
    <div data-testid={`card-${planetId}`}>
      {planetId}:
      {values ? (values.resources === undefined ? `inf-only:${values.influence}` : `${values.resources}/${values.influence}`) : "tile"}:
      {isExhausted ? "exhausted" : "ready"}
    </div>
  ),
}));

const TRIAD: PseudoPlanet = {
  id: "relic:thetriad",
  relic: "thetriad",
  name: "The Triad",
  resources: 5,
  influence: 5,
  exhausted: false,
  spendable: true,
};

describe("PlayerCardPlanetsArea", () => {
  it("deals relic pseudo-planets next to the real planets with their live values", () => {
    render(
      <PlayerCardPlanetsArea planets={["jord"]} pseudoPlanets={[TRIAD]} />,
    );

    expect(screen.getByTestId("card-jord").textContent).toBe("jord:tile:ready");
    expect(screen.getByTestId("card-relic:thetriad").textContent).toBe(
      "relic:thetriad:5/5:ready",
    );
  });

  it("keeps an exhausted pseudo-planet in the rack, marked exhausted", () => {
    render(
      <PlayerCardPlanetsArea
        planets={[]}
        pseudoPlanets={[{ ...TRIAD, exhausted: true }]}
      />,
    );

    expect(screen.getByTestId("card-relic:thetriad").textContent).toBe(
      "relic:thetriad:5/5:exhausted",
    );
  });

  it("passes only influence for a vote-only pseudo-planet (the Syncretone)", () => {
    render(
      <PlayerCardPlanetsArea
        planets={[]}
        pseudoPlanets={[
          {
            id: "relic:absol_syncretone",
            relic: "absol_syncretone",
            name: "The Syncretone",
            resources: 0,
            influence: 4,
            exhausted: false,
            spendable: false,
          },
        ]}
      />,
    );

    expect(screen.getByTestId("card-relic:absol_syncretone").textContent).toBe(
      "relic:absol_syncretone:inf-only:4:ready",
    );
  });
});
