/**
 * Display names of the trailer's six seats, in seat order. A seat created without a name shows
 * its id ("Player p1") wherever the game names the owner, for example under a hero's card in
 * the portrait scene (`docs/trailer/RULES.md` section 3). Plain player names; the user may
 * change them freely.
 */
export const SEAT_NAMES = ["Kasimir", "Vela", "Orin", "Tamsin", "Bram", "Ilse"] as const;

/** The seat's name by index; fails loudly past the sixth seat instead of leaking an id. */
export function seatName(index: number): string {
  const name = SEAT_NAMES[index];
  if (!name) throw new Error(`no trailer seat name for seat ${index + 1}`);
  return name;
}
