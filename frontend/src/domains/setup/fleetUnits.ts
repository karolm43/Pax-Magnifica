/*
 * Starting-fleet helpers shared by the faction summary's fleet chips and the Home
 * setup's ships in space (T-0924): counts are summed per base type, names drop the
 * intro-tech " I" and prefer the faction's own base variant when it has one.
 */
import type { StartingUnit } from "@/api/useNewGame";

/** The fields these helpers read from a unit entry (game unit data or a small stub). */
export type FleetUnitData = {
  id: string;
  name: string;
  baseType?: string;
  faction?: string;
  upgradesFromUnitId?: string;
};

export type FleetUnitLookup = (unitId: string) => FleetUnitData | undefined;

/** Starting-fleet counts by unit base type. */
export function fleetCountsByType(
  units: readonly Pick<StartingUnit, "base_type" | "count">[] | undefined,
): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const unit of units ?? []) {
    counts[unit.base_type] = (counts[unit.base_type] ?? 0) + unit.count;
  }
  return counts;
}

/** Drops the intro-tech mark from a unit name ("Carrier I" -> "Carrier"). */
export function cleanUnitName(name: string): string {
  return name.replace(/\s+I$/i, "").trim();
}

/**
 * The unit to draw for a starting-fleet base type: the faction's own base variant
 * when it has one (Nomad's "Memoria", Argent's "Quetzecoatl"), else the base type.
 */
export function resolveFleetUnitId(
  baseType: string,
  factionUnitIds: readonly string[],
  getUnit: FleetUnitLookup,
): string {
  const candidates = factionUnitIds
    .map((id) => getUnit(id))
    .filter(
      (u): u is FleetUnitData =>
        u !== undefined && u.faction !== undefined && u.baseType === baseType,
    );
  if (candidates.length === 0) return baseType;
  const base = candidates.find((u) => !u.upgradesFromUnitId);
  return (base ?? candidates[0]).id;
}

/** Full display name of a starting-fleet base type (faction variant, cleaned). */
export function fleetUnitName(
  baseType: string,
  factionUnitIds: readonly string[],
  getUnit: FleetUnitLookup,
): string {
  const data = getUnit(resolveFleetUnitId(baseType, factionUnitIds, getUnit));
  return data ? cleanUnitName(data.name) : baseType;
}
