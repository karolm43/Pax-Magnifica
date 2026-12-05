/**
 * The Yin: the egg from which every brother was made, and the pod he is spun in. One shape and one
 * palette for the hero (`HeroFxMarks`) and Indoctrination (`SignatureMarks`). Sources: the emblem
 * (`assets/factions/yin.png`: dark violet, a pink glow, one small golden egg), "The Spinners" in
 * `factionLore.ts` and the gestation pods of Yin Spinner (`cardLore.ts`).
 *
 * The egg stands on (0, 0) and is 96 high. The two halves share one zigzag, so closed they are the
 * whole egg and moved apart they are the cracked shell.
 */
export const YIN_EGG = "M 0 -96 C 22 -96 30 -60 30 -38 C 30 -14 17 0 0 0 C -17 0 -30 -14 -30 -38 C -30 -60 -22 -96 0 -96 Z";

const ZIGZAG = [[-7, -18], [6, -36], [-6, -54], [5, -72]];
const zigzag = ZIGZAG.map(([x, y]) => `L ${x} ${y}`).join(" ");

const half = (side: -1 | 1) =>
  `M 0 -96 C ${side * 22} -96 ${side * 30} -60 ${side * 30} -38 C ${side * 30} -14 ${side * 17} 0 0 0 ${zigzag} Z`;

export const YIN_EGG_HALVES = [
  { side: -1, d: half(-1) },
  { side: 1, d: half(1) },
] as const;

/** The small golden egg in the middle of the emblem: the only warm spot of a Yin drawing. */
export const YIN_CORE = { cy: -44, rx: 10, ry: 14 };

/** Colours of the emblem, read by both CSS modules (`--yin-*`). */
export const YIN_COLORS = {
  "--yin-shell": "#4a2070",
  "--yin-rim": "#e07ad0",
  "--yin-gold": "#f0da58",
} as const;
