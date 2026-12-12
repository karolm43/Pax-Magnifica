/*
 * Geometry of the command sheet mat (CommandWing): the printed hexagon, its pools, and how many
 * tokens a pool can draw without leaving its sector (T-0444). Mat units: flat-top hexagon of
 * radius 100 centred on the origin; the mat is 212 units wide = 100cqi, so 1cqi = 2.12 units.
 */

export type Pt = readonly [number, number];

const H = 50 * Math.sqrt(3);
export const O: Pt = [0, 0];
export const V = {
  r: [100, 0],
  tr: [50, -H],
  tl: [-50, -H],
  l: [-100, 0],
  bl: [-50, H],
  br: [50, H],
} as const satisfies Record<string, Pt>;
export const HEX: Pt[] = [V.tl, V.tr, V.r, V.br, V.bl, V.l];
/** Frame spokes: none to the bottom-left corner - trade goods is one merged pool. */
export const SPOKES: Pt[] = [V.tl, V.tr, V.r, V.br, V.l];
export const VIEW = { x: -106, y: -H - 6, w: 212, h: 2 * H + 12 };
/** Mat units per cqi of the mat. */
export const UNITS_PER_CQI = VIEW.w / 100;

export type SectorId = "tactic" | "fleet" | "strategy" | "tg" | "reinf";

export const SECTORS: Record<SectorId, Pt[]> = {
  tactic: [O, V.tl, V.tr],
  fleet: [O, V.tr, V.r],
  strategy: [O, V.r, V.br],
  tg: [O, V.br, V.bl, V.l],
  reinf: [O, V.l, V.tl],
};

/** Where each pool's content is centred (mat coordinates), clear of the hub. */
export const ANCHOR: Record<SectorId, Pt> = {
  tactic: [0, -56],
  fleet: [54, -32],
  strategy: [54, 33],
  tg: [-22, 52],
  reinf: [-52, -30],
};

/**
 * Side of the pool the pile lies on: the one facing the sector's wide edge. Tactic and strategy
 * narrow downwards to a corner, so their pile sits above the label.
 */
export const PILE_SIDE: Record<SectorId, "top" | "bottom"> = {
  tactic: "top",
  fleet: "bottom",
  strategy: "top",
  tg: "bottom",
  reinf: "bottom",
};

/** Widest pile (cqi) each pool may draw: the sector's width at the pile row, with a margin. */
export const PILE_WIDTH: Record<SectorId, number> = {
  tactic: 26,
  fleet: 22,
  strategy: 24,
  tg: 28,
  reinf: 26,
};

/**
 * A token drawn in a pile (cqi): its width, its height as a share of the width (the image's aspect),
 * and how far each next one may sit from the last. The pool's row heights live only in
 * CommandWing.module.css; the geometry test reads them from there.
 */
export type PileToken = { width: number; aspect: number; minStep: number; maxStep: number };

/** command_token/*.png and fleet_*.png are 85x75 px. */
export const COMMAND_TOKEN: PileToken = { width: 9.6, aspect: 75 / 85, minStep: 2.4, maxStep: 6.8 };
/** tg.png is 55x55 px. */
export const TRADE_GOOD: PileToken = { width: 6.4, aspect: 1, minStep: 1.6, maxStep: 4.4 };

/** Tokens drawn in one pool at most; more are shown as "+n". */
export const PILE_MAX = 8;

/**
 * How a pile of `count` tokens is drawn in `maxWidth` cqi: one overlapping row whose step shrinks
 * with the count, never under `minStep`; what does not fit is left to the "+n" badge.
 */
export function pileLayout(count: number, maxWidth: number, token: PileToken) {
  const room = Math.max(0, maxWidth - token.width);
  const fits = 1 + Math.floor(room / token.minStep + 1e-9);
  const shown = Math.max(0, Math.min(count, PILE_MAX, fits));
  const step = shown > 1 ? Math.min(token.maxStep, room / (shown - 1)) : 0;
  const width = shown > 0 ? token.width + (shown - 1) * step : 0;
  return { shown, step, width, more: Math.max(0, count - shown) };
}
