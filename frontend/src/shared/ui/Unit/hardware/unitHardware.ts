import { getUnitData } from "@/entities/lookup/units";

/**
 * Rule U1 (docs/ANIMATIONS_PLAN.md, "Shared rules from the user's answers"): a faction unit
 * upgrade gets physical hull hardware over the shared sprite, version I and a clearly more
 * upgraded version II. Pilot: the L1Z1X Super Dreadnought (T-0137).
 */
export type UnitHardware = { kind: "super-dreadnought"; level: 1 | 2 };

type UnitLike = {
  id: string;
  baseType?: string;
  faction?: string | null;
  upgradesFromUnitId?: string | null;
};

/**
 * Super Dreadnought level of a unit record: the L1Z1X faction dreadnought from the data
 * (`assets/data/units/pok.json` `l1z1x_dreadnought` = I, `l1z1x_dreadnought2` = II, the upgrade
 * behind `sdn2`). Any other dreadnought (generic `dreadnought`/`dreadnought2`) = null.
 */
export function superDreadnoughtLevel(unit: UnitLike | null | undefined): 1 | 2 | null {
  if (!unit || unit.baseType !== "dreadnought") return null;
  if (unit.faction?.toLowerCase() !== "l1z1x") return null;
  return unit.upgradesFromUnitId ? 2 : 1;
}

/**
 * Hardware for a unit on the board / in the battle window. The version comes from the OWNER's
 * owned units in web-data (`playerData.unitsOwned`, `src/api/web_players.py` `unitsOwned`, which
 * holds `l1z1x_dreadnought2` once `sdn2` is researched). This also covers a Nekro player who
 * assimilated the upgrade. Without player data (setup screen, dev page) the faction's base unit
 * is assumed: an L1Z1X dreadnought is a Super Dreadnought I.
 */
export function resolveUnitHardware(
  unitType: string,
  faction: string | undefined,
  player?: { unitsOwned?: string[] } | null,
): UnitHardware | null {
  if (unitType !== "dn") return null;
  const owned = player?.unitsOwned ?? [];
  for (const id of owned) {
    const unit = getUnitData(id);
    if (unit?.asyncId !== "dn") continue;
    const level = superDreadnoughtLevel(unit);
    return level ? { kind: "super-dreadnought", level } : null;
  }
  if (faction?.toLowerCase() === "l1z1x") return { kind: "super-dreadnought", level: 1 };
  return null;
}
