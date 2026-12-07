/**
 * Types of `fx-sheets.mjs` for the TypeScript side (T-0163). The tool itself is plain ESM so it
 * runs on `node` with no build step; `src/pages/fxSheetsViews.test.ts` imports it and needs a
 * declaration next to it (`moduleResolution: "bundler"` maps `fx-sheets.mjs` to this file).
 */

/** A preview of `/dev/units`, as much of `UnitView` as a capture needs. */
export type FxUnitView = {
  id: string;
  label: string;
  /** The view reads `?version=1|2`: film version I and II separately. */
  version: boolean;
  /** The view reads `?entry=1`: film the fleet arrival as well as the salvo. */
  entry: boolean;
  /** The view reads `?afb=1` (not filmed today; the modes are salvo and entrance). */
  afb: boolean;
};

/** One preview to film: a view id, a card version and a mode. */
export type FxSheet = {
  /** `<view>-<I|II|both>-<salvo|entry>`: file name without `-r<n>` and `.png`. */
  slug: string;
  view: FxUnitView;
  /** `both` when the view ignores `?version=` (the map views show I and II in one frame). */
  version: "I" | "II" | "both";
  mode: "salvo" | "entry";
};

/** A rectangle in viewport CSS pixels. */
export type FxBox = { x: number; y: number; w: number; h: number };

/** Screenshot cadence, in milliseconds. */
export const STEP_MS: number;
/** Last frame of a whole-viewport salvo sheet. */
export const SALVO_MS: number;
/** Last frame of a whole-viewport arrival sheet (the War Sun emergence is ~10.4 s). */
export const ENTRY_MS: number;
/** Last frame of a cropped salvo sheet. */
export const CROP_SALVO_MS: number;
/** Last frame of a cropped arrival sheet without a war sun. */
export const CROP_ENTRY_MS: number;
/** Frames per row of a whole-viewport sheet. */
export const SHEET_COLUMNS: number;
/** Frames per row of a cropped sheet. */
export const CROP_COLUMNS: number;
/** Width of one whole-viewport frame on a sheet. */
export const FRAME_WIDTH: number;
/** Width of one cropped frame on a sheet. */
export const CROP_FRAME_WIDTH: number;
/** Padding around the fleets in a cropped frame. */
export const CROP_PAD_PX: number;
/** The captured stage. */
export const VIEWPORT: { width: number; height: number };
/** `--base` default. */
export const DEFAULT_BASE_URL: string;

/** Parse every `export const UNIT_VIEWS` entry out of the page source. */
export function parseUnitViews(source: string): FxUnitView[];
/** Parse `UNIT_VIEWS` out of `src/pages/DevUnitHardwarePage.tsx`. */
export function readUnitViews(): FxUnitView[];
/** Every preview a full run films: per view, version I + its arrival, then II. */
export function sheetPlan(views: FxUnitView[]): FxSheet[];
/** The `/dev/units?...` address of one preview. */
export function sheetUrl(base: string, sheet: FxSheet): string;
/** Screenshot times of one sheet: 0, 250, 500, ... `maxMs`. */
export function frameTimes(maxMs: number): number[];
/** How long one sheet runs: 4 s salvo, 6 s arrival, 11 s when the row holds a war sun. */
export function sheetMaxMs(mode: "salvo" | "entry", hasWarSun: boolean, crop?: boolean): number;
/** File name of one sheet; a multi-row page numbers its rows `-r1`, `-r2`, ... */
export function sheetFileName(slug: string, rowCount: number, rowIndex?: number): string;
/** The clip of one battle row: union of its fleet boxes, expanded and clamped to the viewport. */
export function cropRect(formations: FxBox[], pad?: number, viewport?: { width: number; height: number }): FxBox;
