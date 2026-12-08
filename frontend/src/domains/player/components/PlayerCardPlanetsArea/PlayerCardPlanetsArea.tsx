import { Group, Box } from "@/ds";
import type { PseudoPlanet } from "@/entities/data/types";
import { PlanetCard } from "../PlanetCard";
import { filterPlanetsByOcean } from "@/entities/game/planets";

type Props = {
  planets: string[];
  /** Relics spent as planet cards (The Triad); rendered after the real planets. */
  pseudoPlanets?: PseudoPlanet[];
  exhaustedPlanetAbilities?: string[];
  exhaustedPlanets?: string[];
  wrap?: "wrap" | "nowrap";
  /** Właściciel (``discordId``) — włącza menu kontekstowe na kartach planet. */
  playerId?: string;
};

export function PlayerCardPlanetsArea({
  planets,
  pseudoPlanets = [],
  exhaustedPlanetAbilities = [],
  exhaustedPlanets = [],
  wrap = "wrap",
  playerId,
}: Props) {
  const { regularPlanets, oceanPlanets } = filterPlanetsByOcean(planets);

  return (
    <>
      <Group gap={4} wrap={wrap} align="flex-start">
        {regularPlanets.map((planetId, index) => (
          <PlanetCard
            key={index}
            planetId={planetId}
            legendaryAbilityExhausted={exhaustedPlanetAbilities.includes(planetId)}
            isExhausted={exhaustedPlanets.includes(planetId)}
            playerId={playerId}
          />
        ))}
        {pseudoPlanets.map((pseudo) => (
          <PlanetCard
            key={pseudo.id}
            planetId={pseudo.id}
            isExhausted={pseudo.exhausted}
            values={
              pseudo.spendable
                ? { resources: pseudo.resources, influence: pseudo.influence }
                : { influence: pseudo.influence }
            }
            playerId={playerId}
          />
        ))}
      </Group>
      {oceanPlanets.length > 0 && (
        <>
          <Box style={{ marginLeft: "2px" }} />
          <Group gap={1} wrap={wrap} align="flex-start">
            {oceanPlanets.map((planetId, index) => (
              <PlanetCard
                key={`ocean-${index}`}
                planetId={planetId}
                legendaryAbilityExhausted={exhaustedPlanetAbilities.includes(planetId)}
                isExhausted={exhaustedPlanets.includes(planetId)}
                playerId={playerId}
              />
            ))}
          </Group>
        </>
      )}
    </>
  );
}
