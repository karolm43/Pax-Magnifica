import { useContext } from "react";
import { GameDataContext } from "@/state/GameContextProvider";
import { resolveFactionUnit, type FactionUnit } from "./factionUnit";

/**
 * Faction unit (rule U1) of a unit whose owner is the player of `faction` in the current game.
 * Reads the game context itself (not through `useGameContext`): some tests mock that hook module
 * partially (`useUnitDrag.test.tsx`).
 */
export function useFactionUnit(unitType: string, faction: string | undefined): FactionUnit | null {
  const gameData = useContext(GameDataContext);
  const player = faction ? gameData?.playerData?.find((p) => p.faction === faction) : undefined;
  return resolveFactionUnit(unitType, faction, player);
}
