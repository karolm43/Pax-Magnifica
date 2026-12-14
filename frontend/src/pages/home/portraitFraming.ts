/*
 * Per-faction portrait framing for the main-menu transmission (T-0538).
 *
 * Presentation-only table keyed by faction id: `scale` multiplies the
 * portrait box, `x`/`y` shift it by that many percent of the box (positive
 * x = right, positive y = down). Factions without an entry — and every
 * faction until the designer tunes values (T-0539) — use the neutral
 * default, so the table can start empty and gain entries one at a time.
 */

export interface PortraitFraming {
  /** Zoom factor applied to the portrait box (sane range 0.5–2). */
  scale: number;
  /** Horizontal shift, % of the portrait box (sane range -50..50). */
  x: number;
  /** Vertical shift, % of the portrait box (sane range -50..50). */
  y: number;
}

/** Neutral framing for factions with no entry in the table. */
export const DEFAULT_PORTRAIT_FRAMING: PortraitFraming = { scale: 1, x: 0, y: 0 };

/**
 * Framing overrides by faction id. Empty for now — values are tuned by the
 * designer in T-0539 (portraits that look wrong, Deepwrought first).
 */
export const PORTRAIT_FRAMING: Record<string, PortraitFraming> = {};

/** Framing for a faction: its table entry, or the neutral default. */
export function framingFor(factionId: string): PortraitFraming {
  const entry = PORTRAIT_FRAMING[factionId];
  return entry ? { ...entry } : { ...DEFAULT_PORTRAIT_FRAMING };
}
