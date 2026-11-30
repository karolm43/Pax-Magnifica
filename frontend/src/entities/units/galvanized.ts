/**
 * Which of several identical units are galvanized is the owner's choice (RULES.md 62.27). The
 * engine counts units, so a choice is always "how many of the picked ones are galvanized".
 *
 * Windows with one −/+ row per unit type split a mixed type into two ordinary rows
 * (`splitGalvanized`, the second one keyed `<type>+galvanized`) and join them again in the request
 * (`mergeGalvanized`). The move picker keeps one counter per type (move bonuses limit both kinds
 * together) and asks only for the galvanized part (`galvanizedRange`).
 */
export const GALVANIZED = "+galvanized";

type Group = {
  baseType: string;
  count: number;
  name?: string;
  damaged?: number;
  galvanized?: number;
  galvanizedDamaged?: number;
};

/** The unit type of a row key (`cruiser+galvanized` -> `cruiser`). */
export const baseTypeOf = (key: string): string =>
  key.endsWith(GALVANIZED) ? key.slice(0, -GALVANIZED.length) : key;

/** Splits every group with galvanized units into "without token" and "galvanized" rows. */
export function splitGalvanized<T extends Group>(groups: T[]): T[] {
  return groups.flatMap((group) => {
    const tokens = Math.min(group.galvanized ?? 0, group.count);
    if (tokens <= 0) return [group];
    const both = group.galvanizedDamaged ?? 0;
    const damaged = group.damaged ?? 0;
    const row = (galvanized: boolean): T => ({
      ...group,
      baseType: galvanized ? `${group.baseType}${GALVANIZED}` : group.baseType,
      count: galvanized ? tokens : group.count - tokens,
      galvanized: galvanized ? tokens : 0,
      galvanizedDamaged: galvanized ? both : 0,
      ...(group.name === undefined
        ? {}
        : { name: galvanized ? `${group.name} (galvanized)` : group.name }),
      ...(group.damaged === undefined
        ? {}
        : { damaged: galvanized ? both : damaged - both }),
    });
    return tokens < group.count ? [row(false), row(true)] : [row(true)];
  });
}

export type GalvanizedItem = { baseType: string; count: number; galvanized: number };

/** Row counts -> request items: one per unit type, with how many of them are galvanized. */
export function mergeGalvanized(counts: Record<string, number>): GalvanizedItem[] {
  const items = new Map<string, GalvanizedItem>();
  for (const [key, count] of Object.entries(counts)) {
    if (count <= 0) continue;
    const baseType = baseTypeOf(key);
    const item = items.get(baseType) ?? { baseType, count: 0, galvanized: 0 };
    item.count += count;
    if (key !== baseType) item.galvanized += count;
    items.set(baseType, item);
  }
  return [...items.values()];
}

/** Legal numbers of galvanized units among `picked` of a group (`min < max` = a real choice). */
export function galvanizedRange(
  count: number,
  galvanized: number,
  picked: number,
): { min: number; max: number } {
  return {
    min: Math.max(0, picked - (count - galvanized)),
    max: Math.min(picked, galvanized),
  };
}

/** The chosen number, kept inside the legal range (no choice yet = the lowest number, shown). */
export function galvanizedValue(
  range: { min: number; max: number },
  chosen: number | undefined,
): number {
  return Math.max(range.min, Math.min(range.max, chosen ?? range.min));
}
