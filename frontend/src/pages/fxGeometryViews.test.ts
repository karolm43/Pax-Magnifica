/**
 * Guard for the geometry audit (T-0167): `scripts/fx-geometry.mjs` must walk exactly the previews of
 * `/dev/units` (the list comes from `UNIT_VIEWS`, via the T-0163 reader) and its verdicts must be the
 * rules the ticket describes - hull distance, sprite offset, inset clips, firing side.
 */
import { describe, expect, it } from "vitest";
import { UNIT_VIEWS } from "./DevUnitHardwarePage";
import { parseUnitViews, readUnitViews, sheetPlan } from "../../scripts/fx-sheets.mjs";
import {
  CENTRE_TOLERANCE,
  ENTRY_MS,
  SALVO_MS,
  SHOT_TOLERANCE_PX,
  WAR_SUN_ENTRY_MS,
  centreOffset,
  distanceToBox,
  insetBox,
  overflowOf,
  shootersOf,
} from "../../scripts/fx-geometry.mjs";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const read = (name: string) => readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");
const source = read("./DevUnitHardwarePage.tsx");

describe("fx-geometry: the sampled list is the page's list", () => {
  it("reads every view of UNIT_VIEWS, in order, with its flags", () => {
    expect(readUnitViews()).toEqual(
      UNIT_VIEWS.map(({ id, label, version, entry, afb }) => ({ id, label, version, entry, afb })),
    );
    expect(parseUnitViews(source)).toEqual(readUnitViews());
  });

  it("samples every preview with a version and a mode", () => {
    const plan = sheetPlan(readUnitViews());
    for (const view of UNIT_VIEWS) {
      expect(plan.filter((sheet) => sheet.view.id === view.id).length).toBe(
        (view.version ? 2 : 1) * (view.entry ? 2 : 1),
      );
    }
  });

  it("runs each mode for the window the ticket names", () => {
    expect(SALVO_MS).toBe(4000);
    expect(ENTRY_MS).toBe(6000);
    expect(WAR_SUN_ENTRY_MS).toBe(11000);
  });
});

describe("fx-geometry: hull distance", () => {
  it("is zero inside the hull and the gap outside it", () => {
    const hull = { x: 100, y: 100, w: 40, h: 20 };
    expect(distanceToBox({ x: 120, y: 110 }, hull)).toBe(0);
    expect(distanceToBox({ x: 120, y: 130 }, hull)).toBe(10);
    expect(distanceToBox({ x: 160, y: 110 }, hull)).toBe(20);
    expect(distanceToBox({ x: 150, y: 140 }, hull)).toBeCloseTo(Math.hypot(10, 20), 5);
  });

  it("flags a shot only past the tolerance", () => {
    const hull = { x: 100, y: 100, w: 40, h: 20 };
    const start = { x: 145, y: 110 };
    expect(distanceToBox(start, hull)).toBeLessThanOrEqual(SHOT_TOLERANCE_PX);
    expect(distanceToBox({ x: 165, y: 110 }, hull)).toBeGreaterThan(SHOT_TOLERANCE_PX);
  });
});

describe("fx-geometry: sprite offset", () => {
  const sprite = { x: 200, y: 100, w: 100, h: 100 };

  it("accepts a part on the sprite and flags one past 20 % of it", () => {
    expect(centreOffset(sprite, sprite).off).toBe(false);
    // 20 px right of centre: exactly at the limit, still accepted.
    expect(centreOffset({ x: 270, y: 150, w: 0, h: 0 }, sprite).off).toBe(false);
    // 21 px right of centre: off (the Prototype War Sun's gantry sat ~40 px out).
    const off = centreOffset({ x: 270.5, y: 150, w: 0, h: 0 }, sprite);
    expect(off.off).toBe(true);
    expect(off.limitX).toBe(sprite.w * CENTRE_TOLERANCE);
    expect(Math.round(off.dx)).toBe(21);
  });
});

describe("fx-geometry: clips and hard edges", () => {
  const box = { x: 100, y: 50, w: 200, h: 100 };

  it("turns an inset into a box and ignores a full-box inset", () => {
    expect(insetBox("inset(0 0 0 92%)", box)).toEqual({ x: 284, y: 50, w: 16, h: 100 });
    expect(insetBox("inset(0 0 0 10%)", box)).toEqual({ x: 120, y: 50, w: 180, h: 100 });
    expect(insetBox("inset(0)", box)).toBeNull();
    expect(insetBox("none", box)).toBeNull();
    expect(insetBox("circle(50%)", box)).toBeNull();
  });

  it("measures how far a child sticks out of its clip", () => {
    const clip = { x: 284, y: 50, w: 16, h: 100 };
    const sprite = { x: 100, y: 50, w: 200, h: 100 };
    // 184 px of the sprite sit left of the 16 px reveal window.
    expect(overflowOf(sprite, clip)).toBe(182);
    expect(overflowOf({ x: 290, y: 60, w: 8, h: 8 }, clip)).toBe(0);
  });
});

describe("fx-geometry: who fired", () => {
  const ships: { id: string; side: string; attrs: Record<string, string>; hull: { x: number; y: number; w: number; h: number } }[] = [
    { id: "cruiser-0@left", side: "left", attrs: { "data-ca": "se:2" }, hull: { x: 0, y: 0, w: 10, h: 10 } },
    { id: "cruiser-0@right", side: "right", attrs: {}, hull: { x: 500, y: 0, w: 10, h: 10 } },
  ];

  it("picks the ships that carry the bolt's look", () => {
    expect(shootersOf({ "data-ca": "se:2" }, ships).map((ship) => ship.id)).toEqual(["cruiser-0@left"]);
  });

  it("falls back to every ship when the look matches none", () => {
    expect(shootersOf({ "data-ca": "corsair" }, ships)).toHaveLength(2);
    expect(shootersOf({}, ships)).toHaveLength(2);
  });
});
