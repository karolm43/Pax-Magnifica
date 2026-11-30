import type { RetreatLoad } from "@/api/boardQueries";

/** Key of one cargo row: unit type in one zone. */
export const cargoKey = (item: { baseType: string; fromZone: string }) =>
  `${item.baseType}@${item.fromZone}`;

/** Capacity used by the picked cargo. */
export function loadUsed(load: RetreatLoad, picks: Record<string, number>): number {
  return load.cargo.reduce((sum, c) => sum + c.cost * (picks[cargoKey(c)] ?? 0), 0);
}

/**
 * Starting picks (RULES.md 39.5 O5): when everything in the space area fits it must come along,
 * so it is pre-loaded; otherwise the player chooses from an empty hold.
 */
export function initialPicks(load: RetreatLoad): Record<string, number> {
  const space = load.cargo.filter((c) => c.fromZone === "space");
  const need = space.reduce((sum, c) => sum + c.cost * c.count, 0);
  if (need > load.capacity) return {};
  return Object.fromEntries(space.map((c) => [cargoKey(c), c.count]));
}

/** Why the load is not legal yet (``null`` = legal): same rule as the engine. */
export function loadProblem(load: RetreatLoad, picks: Record<string, number>): string | null {
  const free = load.capacity - loadUsed(load, picks);
  if (free < 0) return "Too much cargo for your ships.";
  const left = load.cargo.some(
    (c) => c.fromZone === "space" && c.cost <= free && (picks[cargoKey(c)] ?? 0) < c.count,
  );
  return left ? "Fill the free capacity with your units in space." : null;
}
