/**
 * The pictures of the wormhole of a war sun (T-0904): each is painted ONCE, before it opens; after that
 * the compositor only moves them (`WarSunArrival.module.css`).
 *
 * The shape is a funnel seen at an angle. Lengths are in radii of the mouth: the mouth is an ellipse
 * `NARROW` wide and 1 high, its far end lies at `DEEP` - towards the near edge, away from the fleet. The
 * cross-section at depth `s` (1 = mouth, 0 = far end) is the mouth scaled by `s` round `DEEP`, so every
 * picture and every moving ring keeps the same perspective.
 */
export const NARROW = 0.64;
export const DEEP = -0.34;
/** The well and the lip reach this far from the middle, the bent space this far. */
export const WELL_REACH = 1.3;
export const LENS_REACH = 2.4;

type Rgb = readonly [number, number, number];
export type Palette = { dark: Rgb; mid: Rgb; bright: Rgb; hot: Rgb };
export const SPACE: Palette = { dark: [3, 4, 14], mid: [58, 66, 190], bright: [128, 168, 255], hot: [240, 246, 255] };
/** Prototype War Sun (Embers of Muaat): its star forge, the same fire as on the map (`WarSunGates.module.css`). */
export const FORGE: Palette = { dark: [20, 4, 2], mid: [190, 44, 14], bright: [251, 146, 44], hot: [255, 246, 214] };

const clamp = (v: number, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v));
const smooth = (a: number, b: number, v: number) => {
  const u = clamp((v - a) / (b - a));
  return u * u * (3 - 2 * u);
};

const hash = (x: number, y: number) => {
  const h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263);
  const g = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((g ^ (g >>> 16)) >>> 0) / 4294967296;
};
/** Value noise that closes after `turn` cells in x (the way round the funnel). */
function noise(x: number, y: number, turn: number) {
  const [ix, iy] = [Math.floor(x), Math.floor(y)];
  const [fx, fy] = [smooth(0, 1, x - ix), smooth(0, 1, y - iy)];
  const at = (i: number, j: number) => hash((((ix + i) % turn) + turn) % turn, iy + j);
  const top = at(0, 0) + (at(1, 0) - at(0, 0)) * fx;
  const low = at(0, 1) + (at(1, 1) - at(0, 1)) * fx;
  return top + (low - top) * fy;
}
/** Threads of light (0..1): `turn` = share of the way round, `depth` along them. */
function threads(turn: number, depth: number) {
  let sum = 0;
  for (const [cells, along, weight] of [[7, 1.1, 0.5], [17, 1.9, 0.32], [41, 3.1, 0.18]] as const) {
    sum += weight * (1 - Math.abs(2 * noise(turn * cells, depth * along + cells, cells) - 1));
  }
  return clamp((sum - 0.42) / 0.5);
}

/** Colour of light `v`: 0 = dark, 1 = hot. */
function tint({ dark, mid, bright, hot }: Palette, v: number): Rgb {
  const [a, b, u] = v < 0.35 ? [dark, mid, v / 0.35] : v < 0.7 ? [mid, bright, (v - 0.35) / 0.35] : [bright, hot, (v - 0.7) / 0.3];
  const k = clamp(u);
  return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
}

/** Paints `el` (a square reaching `reach` radii from the middle) pixel by pixel; `px` = its size on the screen. */
function paint(el: HTMLCanvasElement, px: number, reach: number, at: (x: number, y: number) => readonly [Rgb, number]) {
  const size = Math.max(2, Math.round(px));
  const ctx = el.getContext("2d");
  if (!ctx) return;
  el.width = size;
  el.height = size;
  const image = ctx.createImageData(size, size);
  for (let j = 0, o = 0; j < size; j += 1) {
    for (let i = 0; i < size; i += 1, o += 4) {
      const [rgb, alpha] = at((((i + 0.5) / size) * 2 - 1) * reach, (((j + 0.5) / size) * 2 - 1) * reach);
      image.data[o] = rgb[0];
      image.data[o + 1] = rgb[1];
      image.data[o + 2] = rgb[2];
      image.data[o + 3] = clamp(alpha) * 255;
    }
  }
  ctx.putImageData(image, 0, 0);
}

/** Which cross-section of the funnel goes through this point, and where on it (radians, 0 = far edge). */
function sectionAt(x: number, y: number) {
  const a = x - DEEP;
  const A = 1 - (DEEP / NARROW) ** 2;
  const B = (2 * a * DEEP) / NARROW ** 2;
  const s = (B + Math.sqrt(B * B + 4 * A * ((a / NARROW) ** 2 + y * y))) / (2 * A);
  return { s, angle: Math.atan2(y, (a + DEEP * s) / NARROW) };
}

/** The well: walls that sink into the dark, threads running down them, and a far light at the bottom. */
export function paintWell(el: HTMLCanvasElement, px: number, palette: Palette) {
  paint(el, px, WELL_REACH, (x, y) => {
    const { s, angle } = sectionAt(x, y);
    if (s > 1.04) return [palette.dark, 0];
    const depth = Math.log(1 / Math.max(s, 0.02));
    // The wall on the far side faces us and catches the light; the near one falls away in shadow.
    const facing = 0.5 + 0.5 * Math.cos(angle);
    const thread = threads(angle / (2 * Math.PI) + 1 + 0.3 * depth, depth);
    const wall = (0.05 + 0.7 * thread) * (0.1 + 0.9 * facing) * Math.exp(-1.25 * depth);
    const lip = 0.3 * facing * smooth(0.8, 1, s);
    const far = 1.15 * Math.exp(-((s / 0.075) ** 2)) + 0.4 * Math.exp(-((s / 0.2) ** 2));
    return [tint(palette, wall + lip + far), 1 - smooth(0.98, 1.04, s)];
  });
}

/** The edge of the mouth. The near half is thick, bright and lies over the sun; the far one is a thin line. */
export function paintRim(el: HTMLCanvasElement, px: number, palette: Palette, near: boolean) {
  paint(el, px, WELL_REACH, (x, y) => {
    const r = Math.hypot(x / NARROW, y);
    const angle = Math.atan2(y, x / NARROW);
    const close = smooth(0.35, -0.75, Math.cos(angle));
    const share = near ? smooth(0.25, -0.2, Math.cos(angle)) : 1 - smooth(0.25, -0.2, Math.cos(angle));
    if (share === 0 || r < 0.2) return [palette.mid, 0];
    const width = 0.02 + 0.15 * close;
    const off = (r - 1) / width;
    const turn = angle / (2 * Math.PI) + 1;
    const thread = threads(turn + 0.05 * off, off * 0.5 + 9);
    // A rounded lip: a hot crest, the outside glows, the inside drops into shadow.
    const crest = Math.exp(-((off - 0.1) ** 2) * 3);
    const body = Math.exp(-(off ** 2) * (off < 0 ? 0.9 : 0.55));
    const glow = 0.45 * Math.exp(-Math.max(0, r - 1) / (0.05 + 0.05 * close));
    const light = 0.3 * body + 0.15 * thread + crest * (0.3 + 0.4 * thread);
    // The near wall behind the lip: torn light between us and the sun.
    const veil = r < 1 ? close * smooth(0.22, 0.75, r) * threads(turn + 0.35 * r, 3 * r + 31) ** 1.4 : 0;
    const lip = Math.max(body * (0.6 + 0.4 * thread), crest, r > 1 ? glow : 0);
    return [tint(palette, lip > veil ? Math.max(light, 0.36) : 0.5), share * Math.max(lip, 0.85 * veil)];
  });
}

/** A ring of torn light, seen straight on: the page flattens it, turns it and moves it up the funnel. */
export function paintStream(el: HTMLCanvasElement, px: number, palette: Palette, seed: number) {
  paint(el, px, 1, (x, y) => {
    const r = Math.hypot(x, y);
    if (r > 1 || r < 0.5) return [palette.mid, 0];
    const turn = Math.atan2(y, x) / (2 * Math.PI) + 1;
    const thread = threads(turn + 0.5 * (1 - r), r * 2.5 + seed * 17);
    const band = smooth(0.5, 0.86, r) * (1 - smooth(0.93, 1, r));
    return [tint(palette, 0.35 + 0.6 * thread), band * thread ** 1.6];
  });
}

/** The part of the backdrop round the mouth, in its own pixels. */
export type Sky = { image: HTMLImageElement; toSky: (x: number, y: number) => { x: number; y: number }; dim: number };

/**
 * Bent space: the real backdrop, its stars dragged round the edge the way a heavy body bends light. Before
 * the wormhole opens the same picture is the place where space strains.
 */
export function paintLens(el: HTMLCanvasElement, px: number, palette: Palette, sky: Sky) {
  const { naturalWidth: w, naturalHeight: h } = sky.image;
  const copy = document.createElement("canvas");
  copy.width = w;
  copy.height = h;
  const ctx = copy.getContext("2d", { willReadFrequently: true });
  if (!ctx) return;
  ctx.drawImage(sky.image, 0, 0);
  const corners = [-1, 1].flatMap((i) => [-1, 1].map((j) => sky.toSky(i * LENS_REACH, j * LENS_REACH)));
  const x0 = Math.floor(clamp(Math.min(...corners.map((c) => c.x)), 0, w - 1));
  const y0 = Math.floor(clamp(Math.min(...corners.map((c) => c.y)), 0, h - 1));
  const cw = Math.ceil(clamp(Math.max(...corners.map((c) => c.x)), x0 + 1, w)) - x0;
  const ch = Math.ceil(clamp(Math.max(...corners.map((c) => c.y)), y0 + 1, h)) - y0;
  const { data } = ctx.getImageData(x0, y0, cw, ch);
  paint(el, px, LENS_REACH, (x, y) => {
    const r = Math.hypot(x / NARROW, y);
    const fade = 1 - smooth(1.25, LENS_REACH, r);
    if (fade === 0) return [palette.dark, 0];
    const pull = r > 1 ? r - (0.85 / r) * fade : r * 0.15;
    const twist = 0.9 * fade ** 2;
    const angle = Math.atan2(y, x / NARROW) + twist;
    const from = sky.toSky(Math.cos(angle) * pull * NARROW, Math.sin(angle) * pull);
    const o = (clamp(Math.round(from.y) - y0, 0, ch - 1) * cw + clamp(Math.round(from.x) - x0, 0, cw - 1)) * 4;
    // Light piles up at the edge.
    const heap = Math.exp(-Math.abs(r - 1) * 5);
    const gain = sky.dim * (1 + 0.8 * heap);
    const [mr, mg, mb] = palette.mid;
    return [
      [data[o] * gain + mr * 0.3 * heap, data[o + 1] * gain + mg * 0.3 * heap, data[o + 2] * gain + mb * 0.3 * heap],
      smooth(0, 0.45, fade),
    ];
  });
}
