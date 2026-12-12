import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import {
  ANCHOR,
  COMMAND_TOKEN,
  PILE_MAX,
  PILE_SIDE,
  PILE_WIDTH,
  SECTORS,
  TRADE_GOOD,
  UNITS_PER_CQI,
  pileLayout,
  type Pt,
  type SectorId,
} from "./commandSheetGeometry";

const IDS = Object.keys(SECTORS) as SectorId[];
const tokenOf = (id: SectorId) => (id === "tg" ? TRADE_GOOD : COMMAND_TOKEN);

/** The pool's row sizes come from the stylesheet itself, so a CSS edit is checked here too. */
const CSS = readFileSync(resolve(__dirname, "CommandWing.module.css"), "utf-8");

/** One declaration of a top-level rule whose selector is exactly `selector`. */
function decl(selector: string, prop: string): string {
  const esc = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const block = new RegExp(`(?:^|\\n)${esc} \\{([^}]*)\\}`).exec(CSS)?.[1];
  if (block === undefined) throw new Error(`no rule "${selector}" in CommandWing.module.css`);
  const value = new RegExp(`(?:^|[;\\s])${prop}:\\s*([^;]+);`).exec(block)?.[1];
  if (value === undefined) throw new Error(`no ${prop} in "${selector}"`);
  return value.trim();
}

/** A size in cqi of a mat `matPx` wide: `<n>cqi` or `max(<px>px, <n>cqi)` (the 12 px floor). */
function cqi(value: string, matPx: number): number {
  const pxPerCqi = matPx / 100;
  const plain = /^(\d*\.?\d+)cqi$/.exec(value);
  if (plain) return Number(plain[1]);
  const floored = /^max\((\d*\.?\d+)px,\s*(\d*\.?\d+)cqi\)$/.exec(value);
  if (floored) return Math.max(Number(floored[1]) / pxPerCqi, Number(floored[2]));
  throw new Error(`unsupported size "${value}" - teach commandSheetGeometry.test.ts to read it`);
}

/** Row heights (cqi) of one pool on a mat `matPx` wide, read from the CSS. */
function rows(id: SectorId, matPx: number) {
  const labelSel = id === "reinf" ? '.pool[data-kind="reinf"] .label' : ".label";
  const line = (sel: string, fontSel = sel) =>
    cqi(decl(fontSel, "font-size"), matPx) * Number(decl(sel, "line-height"));
  return {
    gap: cqi(decl(".pool", "gap"), matPx),
    label: line(".label", labelSel),
    value: line(".value"),
    pile: cqi(decl(".pile", "height"), matPx),
    fleetUse: line(".fleetUse"),
  };
}

/** The sector's printed field (the polygon shrunk to 94% around its centroid, as drawn). */
function field(id: SectorId): Pt[] {
  const pts = SECTORS[id];
  const cx = pts.reduce((s, p) => s + p[0], 0) / pts.length;
  const cy = pts.reduce((s, p) => s + p[1], 0) / pts.length;
  return pts.map(([x, y]) => [cx + (x - cx) * 0.94, cy + (y - cy) * 0.94] as Pt);
}

/** Point inside a convex polygon (edges may be crossed either way round). */
function inside([px, py]: Pt, poly: Pt[]): boolean {
  let sign = 0;
  for (let i = 0; i < poly.length; i++) {
    const [ax, ay] = poly[i];
    const [bx, by] = poly[(i + 1) % poly.length];
    const s = Math.sign((bx - ax) * (py - ay) - (by - ay) * (px - ax));
    if (s === 0) continue;
    if (sign === 0) sign = s;
    else if (s !== sign) return false;
  }
  return true;
}

/**
 * What a pile of `count` covers, in mat units: its tokens at their real size (width x aspect,
 * centred in the row - a token taller than the row pokes out of it) and the row box that holds the
 * "+n" badge. The pool is centred on its anchor (`translate(-50%, -50%)`).
 */
function pileBox(id: SectorId, count: number, matPx: number): Pt[] {
  const r = rows(id, matPx);
  const token = tokenOf(id);
  const above = r.label + r.gap + r.value + r.gap;
  const total = above + r.pile + (id === "fleet" ? r.gap + r.fleetUse : 0);
  const [ax, ay] = ANCHOR[id];
  const top = -total / 2 + (PILE_SIDE[id] === "top" ? 0 : above);
  const mid = ay + (top + r.pile / 2) * UNITS_PER_CQI;
  const halfH = (Math.max(r.pile, token.width * token.aspect) / 2) * UNITS_PER_CQI;
  const halfW = (pileLayout(count, PILE_WIDTH[id], token).width / 2) * UNITS_PER_CQI;
  return [
    [ax - halfW, mid - halfH],
    [ax + halfW, mid - halfH],
    [ax + halfW, mid + halfH],
    [ax - halfW, mid + halfH],
  ];
}

/** Mat widths (px): a narrow single-column board, the capped 380 px mat, a wide sheet. */
const MAT_PX = [260, 380, 720];

describe("pileLayout", () => {
  it("keeps the usual spacing for a few tokens", () => {
    expect(pileLayout(3, 26, COMMAND_TOKEN)).toMatchObject({ shown: 3, step: 6.8, more: 0 });
    expect(pileLayout(0, 26, COMMAND_TOKEN)).toMatchObject({ shown: 0, width: 0, more: 0 });
  });

  it("tightens the overlap, then hands the rest to +n", () => {
    const seven = pileLayout(7, 26, COMMAND_TOKEN);
    expect(seven.shown).toBe(7);
    expect(seven.step).toBeLessThan(COMMAND_TOKEN.maxStep);
    expect(seven.step).toBeGreaterThanOrEqual(COMMAND_TOKEN.minStep);
    expect(pileLayout(16, 26, COMMAND_TOKEN)).toMatchObject({ shown: 7, more: 9 });
    expect(pileLayout(20, 28, TRADE_GOOD)).toMatchObject({ shown: PILE_MAX, more: 12 });
  });
});

describe("command sheet piles stay inside their sector (T-0444)", () => {
  it("reads the pool's row sizes from the stylesheet", () => {
    const r = rows("fleet", 720);
    expect(r).toEqual({ gap: 0.6, label: 4.2 * 1.25, value: 7.5, pile: 9, fleetUse: 3.4 * 1.25 });
    // The 12 px floor makes the small reinforcement label taller on a narrow mat.
    expect(rows("reinf", 260).label).toBeCloseTo((12 / 2.6) * 1.25);
  });

  it.each(IDS)("%s: every token of the pile fits the sector at every count and mat size", (id) => {
    for (const matPx of MAT_PX) {
      for (let count = 0; count <= 30; count++) {
        const { width, shown, more } = pileLayout(count, PILE_WIDTH[id], tokenOf(id));
        expect(width).toBeLessThanOrEqual(PILE_WIDTH[id] + 1e-9);
        expect(shown + more).toBe(count);
        for (const corner of pileBox(id, count, matPx)) {
          const at = `${id} x${count} @${matPx}px corner ${corner.map((n) => n.toFixed(1)).join(",")}`;
          expect(inside(corner, field(id)), at).toBe(true);
        }
      }
    }
  });
});
