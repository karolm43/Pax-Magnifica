/**
 * Guard for the frame-audit tool (T-0163): `scripts/fx-sheets.mjs` must film exactly the previews
 * `src/pages/DevUnitHardwarePage.tsx` declares, in the same order and with the same flags.
 *
 * The script does not keep a second list - it parses `UNIT_VIEWS` - so this test is what catches a
 * parse that silently stops matching (a renamed helper, a new field, a bracket in a label). It also
 * pins the crop contract: one sheet per battle row, a clip around the fleets, and the short windows
 * that keep a cropped sheet readable.
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { UNIT_VIEWS } from "./DevUnitHardwarePage";
import {
  CROP_ENTRY_MS,
  CROP_PAD_PX,
  CROP_SALVO_MS,
  ENTRY_MS,
  SALVO_MS,
  STEP_MS,
  VIEWPORT,
  cropRect,
  parseUnitViews,
  readUnitViews,
  sheetFileName,
  sheetMaxMs,
  sheetPlan,
  sheetUrl,
} from "../../scripts/fx-sheets.mjs";

const read = (name: string) => readFileSync(fileURLToPath(new URL(name, import.meta.url)), "utf8");
const source = read("./DevUnitHardwarePage.tsx");

describe("fx-sheets: the filmed list is the page's list", () => {
  it("reads every view of UNIT_VIEWS, in order, with its flags", () => {
    expect(parseUnitViews(source)).toEqual(
      UNIT_VIEWS.map(({ id, label, version, entry, afb }) => ({ id, label, version, entry, afb })),
    );
  });

  it("reads the page file itself, not a copy", () => {
    expect(readUnitViews()).toEqual(parseUnitViews(source));
    expect(readUnitViews().map((view) => view.id)).toContain("battle");
  });
});

describe("fx-sheets: the sheet plan", () => {
  const plan = sheetPlan(parseUnitViews(source));

  it("films one preview per version and mode the view reads", () => {
    const expected = UNIT_VIEWS.flatMap((view) => {
      const versions = view.version ? 2 : 1;
      const modes = view.entry ? 2 : 1;
      return Array.from({ length: versions * modes }, () => view.id);
    });
    expect(plan.length).toBe(expected.length);
    expect(plan.length).toBeGreaterThan(20);
  });

  it("gives a version II and an entrance sheet only where the view reads them", () => {
    for (const view of UNIT_VIEWS) {
      const versions = view.version ? ["I", "II"] : ["both"];
      const modes = view.entry ? ["salvo", "entry"] : ["salvo"];
      const expected = versions.flatMap((version) =>
        modes.map((mode) => `${view.id}-${version}-${mode}`),
      );
      const actual = plan.filter((sheet) => sheet.view.id === view.id).map((sheet) => sheet.slug);
      expect(actual).toEqual(expected);
    }
    // A view without `?version=` shows I and II in one frame: one preview, not two.
    expect(plan.some((sheet) => sheet.slug.includes("-both-"))).toBe(true);
    expect(plan.find((sheet) => sheet.slug === "map-both-salvo")).toBeDefined();
  });

  it("names every preview once, and nothing else", () => {
    expect(new Set(plan.map((sheet) => sheet.slug)).size).toBe(plan.length);
    // 0, 250, ... 6000 -> 25 frames; ... 11000 -> 45; cropped salvo 4000 -> 17.
    expect(SALVO_MS / STEP_MS + 1).toBe(25);
    expect(ENTRY_MS / STEP_MS + 1).toBe(45);
    expect(CROP_SALVO_MS / STEP_MS + 1).toBe(17);
    expect(CROP_ENTRY_MS / STEP_MS + 1).toBe(25);
  });

  it("addresses a preview by the params its view reads", () => {
    const find = (slug: string) => {
      const sheet = plan.find((candidate) => candidate.slug === slug);
      if (!sheet) throw new Error(`no sheet ${slug}`);
      return sheet;
    };
    expect(sheetUrl("http://127.0.0.1:5363", find("battle-II-entry"))).toBe(
      "http://127.0.0.1:5363/dev/units?view=battle&version=2&entry=1",
    );
    expect(sheetUrl("http://127.0.0.1:5363/", find("cruiser-I-salvo"))).toBe(
      "http://127.0.0.1:5363/dev/units?view=cruiser&version=1",
    );
    // No `?version=` for a map view and no `?entry=` for a salvo.
    expect(sheetUrl("http://127.0.0.1:5363", find("map-both-salvo"))).toBe(
      "http://127.0.0.1:5363/dev/units?view=map",
    );
    expect(sheetUrl("http://127.0.0.1:5363", find("dock-II-salvo"))).toBe(
      "http://127.0.0.1:5363/dev/units?view=dock&version=2",
    );
  });
});

describe("fx-sheets: crop mode", () => {
  it("runs a cropped sheet for 4 s / 6 s, and the full 11 s only for a war sun row", () => {
    expect(sheetMaxMs("salvo", false)).toBe(CROP_SALVO_MS);
    expect(sheetMaxMs("entry", false)).toBe(CROP_ENTRY_MS);
    expect(sheetMaxMs("entry", true)).toBe(ENTRY_MS);
    // `--crop none` keeps the first ticket's windows.
    expect(sheetMaxMs("salvo", false, false)).toBe(SALVO_MS);
    expect(sheetMaxMs("entry", false, false)).toBe(ENTRY_MS);
    expect(sheetMaxMs("entry", true, false)).toBe(ENTRY_MS);
  });

  it("clips to the row's fleets, expanded by 160 px", () => {
    const box = cropRect([
      { x: 300, y: 200, w: 200, h: 100 },
      { x: 900, y: 220, w: 300, h: 100 },
    ]);
    expect(box).toEqual({
      x: 300 - CROP_PAD_PX,
      y: 200 - CROP_PAD_PX,
      w: 1200 + CROP_PAD_PX - (300 - CROP_PAD_PX),
      h: 320 + CROP_PAD_PX - (200 - CROP_PAD_PX),
    });
  });

  it("stays inside the viewport", () => {
    expect(cropRect([{ x: 0, y: 0, w: 1600, h: 900 }])).toEqual({
      x: 0,
      y: 0,
      w: VIEWPORT.width,
      h: VIEWPORT.height,
    });
    const corner = cropRect([{ x: 1500, y: 800, w: 100, h: 100 }]);
    expect(corner.x + corner.w).toBe(VIEWPORT.width);
    expect(corner.y + corner.h).toBe(VIEWPORT.height);
  });

  it("falls back to the whole viewport when a preview has no fleets", () => {
    // The map views have no `[data-formation]`: one whole-viewport sheet.
    expect(cropRect([])).toEqual({ x: 0, y: 0, w: VIEWPORT.width, h: VIEWPORT.height });
    expect(cropRect([{ x: 10, y: 10, w: 0, h: 0 }])).toEqual({
      x: 0,
      y: 0,
      w: VIEWPORT.width,
      h: VIEWPORT.height,
    });
  });

  it("numbers the sheets of a multi-row page", () => {
    expect(sheetFileName("ground-II-entry", 1, 0)).toBe("ground-II-entry.png");
    expect(sheetFileName("ground-II-entry", 3, 0)).toBe("ground-II-entry-r1.png");
    expect(sheetFileName("ground-II-entry", 3, 2)).toBe("ground-II-entry-r3.png");
  });
});
