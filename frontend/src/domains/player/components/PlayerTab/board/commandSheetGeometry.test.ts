import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import {
  COMMAND_TOKEN,
  PILE_MAX,
  PILE_WIDTH,
  PLACE,
  SECTORS,
  TRADE_GOOD,
  UNITS_PER_CQI,
  band,
  field,
  pileLayout,
  spanAt,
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

/** What a pile of `count` covers, in mat units: the row box or its tokens, whichever is taller. */
function pileBox(id: SectorId, count: number, matPx: number): Pt[] {
  const token = tokenOf(id);
  const [x, y] = PLACE[id].pile;
  const halfH = (Math.max(cqi(decl(".pile", "height"), matPx), token.width * token.aspect) / 2) * UNITS_PER_CQI;
  const halfW = (pileLayout(count, PILE_WIDTH[id], token).width / 2) * UNITS_PER_CQI;
  return [
    [x - halfW, y - halfH],
    [x + halfW, y - halfH],
    [x + halfW, y + halfH],
    [x - halfW, y + halfH],
  ];
}

/** The names as `CommandWing` prints them. */
const NAME: Record<SectorId, string> = {
  tactic: "Tactic", fleet: "Fleet", strategy: "Strategy", tg: "Trade goods", reinf: "Reinforcements",
};
/** What may stand beside the name of the fleet pool, up to the longest. */
const NOTES = ["Full 3/3", "Full 16/16", "Largest 10/16"];
/** Average width of a letter, in em: the bold name and the lighter note (measured on the page: 0.53 and 0.43 at most). */
const NAME_EM = 0.53;
const NOTE_EM = 0.45;

/** Width of a name with its note, in mat units. */
function labelWidth(id: SectorId, note: string, matPx: number): number {
  const name = NAME[id].length * NAME_EM * cqi(decl(".label", "font-size"), matPx);
  const beside = note && cqi(decl(".label", "gap"), matPx) + note.length * NOTE_EM * cqi(decl(".fleetUse", "font-size"), matPx);
  return (name + Number(beside)) * UNITS_PER_CQI;
}

/** Mat widths (px): a narrow single-column board, the capped 380 px mat, a wide sheet. */
const MAT_PX = [260, 380, 720];

describe("pileLayout", () => {
  it("keeps the usual spacing for a few tokens", () => {
    expect(pileLayout(3, 26, COMMAND_TOKEN)).toMatchObject({ shown: 3, step: 6.8, more: 0 });
    expect(pileLayout(0, 26, COMMAND_TOKEN)).toMatchObject({ shown: 0, width: 0, more: 0 });
  });

  it("tightens the overlap, then hands the rest to +n", () => {
    const seven = pileLayout(7, 22, COMMAND_TOKEN);
    expect(seven.shown).toBe(7);
    expect(seven.step).toBeLessThan(COMMAND_TOKEN.maxStep);
    expect(seven.step).toBeGreaterThanOrEqual(COMMAND_TOKEN.minStep);
    expect(pileLayout(16, 22, COMMAND_TOKEN)).toMatchObject({ shown: 7, more: 9 });
    expect(pileLayout(20, 28, TRADE_GOOD)).toMatchObject({ shown: PILE_MAX, more: 12 });
  });
});

describe("command sheet piles stay inside their sector (T-0444)", () => {
  it.each(IDS)("%s: the name and its note stand on their band and the number inside the field", (id) => {
    for (const matPx of MAT_PX.filter((px) => px >= 380)) {
      const { label, value } = PLACE[id];
      const nameH = cqi(decl(".label", "font-size"), matPx) * Number(decl(".label", "line-height")) * UNITS_PER_CQI;
      const [top, bottom] = [band(id)[0][1], band(id)[2][1]];
      expect(label[1] - nameH / 2).toBeGreaterThanOrEqual(top);
      expect(label[1] + nameH / 2).toBeLessThanOrEqual(bottom);
      for (const note of id === "fleet" ? ["", ...NOTES] : [""]) {
        const halfW = labelWidth(id, note, matPx) / 2;
        for (const y of [label[1] - nameH / 2, label[1] + nameH / 2]) {
          const [left, right] = spanAt(field(id), y);
          const at = `${NAME[id]} ${note} @${matPx}px`;
          expect(label[0] - halfW, at).toBeGreaterThan(left);
          expect(label[0] + halfW, at).toBeLessThan(right);
        }
      }
      // Two digits of the heading face are about as wide as the number is tall.
      const half = (cqi(decl(".value", "font-size"), matPx) / 2) * UNITS_PER_CQI;
      for (const y of [value[1] - half, value[1] + half]) {
        const [left, right] = spanAt(field(id), y);
        expect(value[0] - half, `${id} number`).toBeGreaterThan(left);
        expect(value[0] + half, `${id} number`).toBeLessThan(right);
      }
    }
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
