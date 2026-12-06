import { useContext } from "react";
import { GameDataContext } from "@/state/GameContextProvider";
import { resolveUnitHardware, type UnitHardware } from "./unitHardware";

/**
 * Hardware of a unit whose owner is the player of `faction` in the current game (if any).
 * Reads the game context itself (not through `useGameContext`): `<Unit>` renders in many
 * places, some of them under tests that mock that hook module partially.
 */
export function useUnitHardware(
  unitType: string,
  faction: string | undefined,
): UnitHardware | null {
  const gameData = useContext(GameDataContext);
  if (unitType !== "dn") return null;
  const player = faction
    ? gameData?.playerData?.find((p) => p.faction === faction)
    : undefined;
  return resolveUnitHardware(unitType, faction, player);
}
