import { useGameData } from "@/state/useGameContext";

/**
 * Whether a planet's legendary ability card is spent. It exhausts apart from the planet card, and only
 * the planet's controller lists it, so whoever has it on their list is the controller.
 */
export function usePlanetAbilityExhausted(planetId: string): boolean {
  const players = useGameData()?.playerData;
  return players?.some((p) => p.exhaustedPlanetAbilities?.includes(planetId)) ?? false;
}
