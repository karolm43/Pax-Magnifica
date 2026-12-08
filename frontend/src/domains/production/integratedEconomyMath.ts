import type { CartLine } from "./productionMath";

/*
 * PAX Integrated Economy (R67 §67.8, C_technology): "When you use the PRODUCTION abilities in your
 * home system: You may place up to 1 of the produced units in an adjacent system for every 2
 * structures you have on the board." The maths live here, pure - mirror of
 * `core/production.validate_adjacent` (the engine still validates and can refuse a blockaded
 * system). A ground force goes onto a planet the player controls in the destination system
 * (⚠️ ASSUMPTION - the card names only the system).
 */

/** One marked cart line: its produced units go to a system next door instead of the producing one. */
export type AdjacentMark = {
  baseType: string;
  /** Zone of the cart line the units come from (where they would normally be placed). */
  lineZone: string;
  /** Destination system (a neighbour of the producing one, from the view's `destinations`). */
  position: string;
  /** Destination planet of a ground force; null for a ship (it goes to the space area). */
  planet: string | null;
  count: number;
};

/** One item of `POST /tactical/produce` ``adjacent`` (keys exactly as the API schema). */
export type AdjacentItem = {
  position: string;
  baseType: string;
  count: number;
  /** Planet id for a ground force; absent for a ship (space area). */
  zone?: string;
};

/** Identity of a cart line: one produced unit type in one zone = one destination. */
export const lineKey = (line: { baseType: string; zone: string }): string =>
  `${line.baseType}|${line.zone}`;

/** Identity of a mark's cart line. */
export const markKey = (mark: AdjacentMark): string => `${mark.baseType}|${mark.lineZone}`;

export const markedTotal = (marks: AdjacentMark[]): number =>
  marks.reduce((n, mark) => n + mark.count, 0);

/** Mark of this cart line (null = the line stays in the producing system). */
export const markOf = (marks: AdjacentMark[], line: CartLine): AdjacentMark | undefined =>
  marks.find((mark) => markKey(mark) === lineKey(line));

/**
 * Marks kept only for units still in the order and within the allowance (the player removed units
 * from the cart or the allowance shrank): counts are clamped, lines that vanished are dropped.
 */
export function trimMarks(
  marks: AdjacentMark[],
  cart: CartLine[],
  allowance: number,
): AdjacentMark[] {
  const out: AdjacentMark[] = [];
  let room = Math.max(0, allowance);
  for (const mark of marks) {
    const line = cart.find((l) => lineKey(l) === markKey(mark));
    if (!line || room <= 0) continue;
    const count = Math.min(mark.count, line.count, room);
    if (count <= 0) continue;
    room -= count;
    out.push({ ...mark, count });
  }
  return out;
}

/** Marks as the request body: one adjacent placement per marked cart line. */
export function adjacentItems(marks: AdjacentMark[]): AdjacentItem[] {
  return marks.map((mark) => ({
    position: mark.position,
    baseType: mark.baseType,
    count: mark.count,
    ...(mark.planet ? { zone: mark.planet } : {}),
  }));
}
