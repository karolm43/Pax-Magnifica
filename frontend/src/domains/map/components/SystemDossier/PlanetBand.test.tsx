import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { TilePlanet } from "@/entities/game/types";
import { PlanetBand } from "./PlanetBand";
import type { FactionHelpers } from "./useFactionHelpers";

const world = vi.hoisted(() => ({ spent: [] as string[] }));
vi.mock("@/state/useGameContext", async (original) => ({
  ...(await original<object>()),
  useGameData: () => ({ playerData: [{ faction: "hacan", exhaustedPlanetAbilities: world.spent }] }),
}));

const helpers = { playerFor: () => undefined, displayName: (f: string) => f } as unknown as FactionHelpers;
const band = (exhausted: boolean) =>
  render(
    <PlanetBand planetId="avernus" helpers={helpers} attacker={null}
      planetTile={{ controlledBy: "hacan", exhausted, unitsByFaction: {}, attachments: [] } as unknown as TilePlanet} />,
  );

describe("PlanetBand: the legendary ability has its own state", () => {
  it("says Exhausted for a spent ability of a ready planet", () => {
    world.spent = ["avernus"];
    band(false);
    expect(screen.getByText("Exhausted").closest("p")).not.toBeNull();
  });

  it("does not take the planet's state for the ability's", () => {
    world.spent = [];
    band(true);
    expect(screen.getByText("Exhausted").closest("p")).toBeNull();
  });
});
