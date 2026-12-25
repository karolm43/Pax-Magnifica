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

/** The printed field of a pool: its sector drawn in a little, so the frame runs between the fields. */
export function field(id: SectorId): Pt[] {
  const pts = SECTORS[id];
  const cx = pts.reduce((s, p) => s + p[0], 0) / pts.length;
  const cy = pts.reduce((s, p) => s + p[1], 0) / pts.length;
  return pts.map(([x, y]) => [cx + (x - cx) * 0.94, cy + (y - cy) * 0.94] as Pt);
}

/** Leftmost and rightmost point of a convex polygon at height `y`. */
export function spanAt(poly: Pt[], y: number): [number, number] {
  const xs = poly.flatMap(([ax, ay], i) => {
    const [bx, by] = poly[(i + 1) % poly.length];
    if (y < Math.min(ay, by) - 1e-9 || y > Math.max(ay, by) + 1e-9) return [];
    return ay === by ? [ax, bx] : [ax + ((bx - ax) * (y - ay)) / (by - ay)];
  });
  return [Math.min(...xs), Math.max(...xs)];
}

/** Height of the name's band. */
const BAND = 16;

/** The strip along the wide edge of a field that carries the pool's name. */
export function band(id: SectorId): Pt[] {
  const poly = field(id);
  const ys = poly.map((p) => p[1]);
  const [y0, y1] = WIDE_EDGE[id] === "top" ? [Math.min(...ys), Math.min(...ys) + BAND] : [Math.max(...ys) - BAND, Math.max(...ys)];
  const [a, b] = spanAt(poly, y0);
  const [d, c] = spanAt(poly, y1);
  return [[a, y0], [b, y0], [c, y1], [d, y1]];
}

/** The side a field is wide on: the name goes there, the tokens next to it, the number into the narrow corner. */
export const WIDE_EDGE: Record<SectorId, "top" | "bottom"> = {
  tactic: "top",
  fleet: "bottom",
  strategy: "top",
  tg: "top",
  reinf: "bottom",
};

/** Centres of the pool's name, tokens and number (mat coordinates); the names beside the hub keep clear of it. */
export const PLACE: Record<SectorId, { label: Pt; pile: Pt; value: Pt }> = {
  tactic: { label: [0, -77], pile: [0, -57], value: [0, -34] },
  fleet: { label: [54, -9.7], pile: [50, -29.6], value: [50, -52.6] },
  strategy: { label: [54, 9.7], pile: [50, 29.6], value: [50, 52.6] },
  tg: { label: [-54, 10.6], pile: [-25, 60], value: [-25, 35] },
  reinf: { label: [-54, -9.7], pile: [-50, -29.6], value: [-50, -52.6] },
};

/** Widest pile (cqi) each pool may draw: the field's width at the pile row, with a margin. */
export const PILE_WIDTH: Record<SectorId, number> = { tactic: 22, fleet: 22, strategy: 22, tg: 30, reinf: 22 };

/**
 * A token drawn in a pile (cqi): its width, its height as a share of the width (the image's aspect),
 * and how far each next one may sit from the last. The pool's row heights live only in
 * CommandWing.module.css; the geometry test reads them from there.
 */
export type PileToken = { width: number; aspect: number; minStep: number; maxStep: number };

/** command_token/*.png and fleet_*.png are 85x75 px. */
export const COMMAND_TOKEN: PileToken = { width: 9.6, aspect: 75 / 85, minStep: 2, maxStep: 6.8 };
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
