#!/usr/bin/env node
/**
 * fx-sheets - film every `/dev/units` preview and write one contact sheet per battle row (T-0163).
 *
 * A single still per ticket missed clipped boxes, effects in the wrong place and broken motion
 * ("war sun muaat jak wchodzi to widać kwadrat animacji jak się odcina i przy II odpala się
 * animacja gdzie indziej"). This tool takes real screenshots over time - no `?at=` freeze, because
 * the freeze pauses WAAPI/CSS and hides timing bugs - and lays them out in a grid with the
 * millisecond under each frame.
 *
 * The tool starts nothing itself. Two servers are needed (stop them afterwards):
 *
 *   uv run python scripts/e2e_server.py --port 8163
 *   CUSTODIAN_BACKEND=http://127.0.0.1:8163 npx vite --port 5363 --strictPort
 *   npm run fx:sheets -- --base http://127.0.0.1:5363
 *
 * Flags:
 *   --base <url>       http://127.0.0.1:5273 by default
 *   --out <dir>        frontend/test-results/fx-sheets/ by default
 *   --crop units|none  `units` (default) crops every frame to the battle row's fleets; `none` keeps
 *                      the whole 1600x900 viewport
 *   --only <viewId>    one preview; narrow it further with --version 1|2 and --mode entry|salvo
 *                      (a multi-row preview still yields one sheet per row)
 *
 * Crop mode (default): the frame is clipped to the union box of the row's `[data-formation]` fleets
 * expanded by 160 px and clamped to the viewport, so a clipped ship or a misplaced effect is
 * visible at a glance. The box is measured ONCE, at the last frame time (the ships are home then)
 * and reused for every frame of that sheet, so the frames align. A page with several battle rows
 * (ground/destroyer/all144: three, cruiser/heavy/cvcf/all145/all146: two) gets one sheet per row:
 * `<view>-<I|II|both>-<salvo|entry>-r<n>.png`. Previews with no battle row (the map ones) keep the
 * whole viewport in one sheet. Crop mode films 0..4000 ms for a salvo and 0..6000 ms for an
 * entrance - 0..11000 ms only when that row holds a war sun (`[data-base="ws"]`, which covers the
 * Prototype War Sun too), because the emergence runs long.
 *
 * The preview list is not copied here: it is read out of `export const UNIT_VIEWS` in
 * `src/pages/DevUnitHardwarePage.tsx`, the page's own single source of truth. The array literal is
 * evaluated with stub helpers, so a new view or a new flag reaches this script without an edit;
 * `src/pages/fxSheetsViews.test.ts` fails if the read ever drifts from the page.
 *
 * Timing: after `goto` the script waits for the page's own `data-frozen` attribute (documented on
 * the page as "the frame is ready": two frames after mount, so animations have started) and then
 * calls that instant t = 0. Every frame stores the delay measured from that instant, so the number
 * under a frame is what really happened, not what was requested.
 */
import { mkdir, writeFile } from "node:fs/promises";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

/** Where `/dev/units` lives; always the page module itself. */
const PAGE_FILE = "../src/pages/DevUnitHardwarePage.tsx";

/**
 * Absolute path of the page, resolved when asked for.
 *
 * The vitest guard imports this module through Vite, where `import.meta.url` is not a `file:` URL;
 * there the repo path is taken from the cwd (the test runner's root, `frontend/`).
 */
function pagePath() {
  const url = new URL(PAGE_FILE, import.meta.url);
  return url.protocol === "file:"
    ? fileURLToPath(url)
    : join(process.cwd(), "src", "pages", "DevUnitHardwarePage.tsx");
}

/** `frontend/test-results/fx-sheets/` - next to the script, so the cwd does not matter. */
function defaultOutDir() {
  const url = new URL("../test-results/fx-sheets/", import.meta.url);
  return url.protocol === "file:"
    ? fileURLToPath(url)
    : join(process.cwd(), "test-results", "fx-sheets");
}

/** Screenshot cadence, in milliseconds (ticket T-0163). */
export const STEP_MS = 250;
/** Last frame of a whole-viewport salvo sheet. */
export const SALVO_MS = 6000;
/** Last frame of a whole-viewport fleet arrival (the War Sun emergence is ~10.4 s). */
export const ENTRY_MS = 11000;
/** Last frame of a cropped salvo sheet: the volley has landed well before 4 s. */
export const CROP_SALVO_MS = 4000;
/** Last frame of a cropped arrival sheet when the row has no war sun. */
export const CROP_ENTRY_MS = 6000;
/** Frames per row of a whole-viewport sheet. */
export const SHEET_COLUMNS = 6;
/** Frames per row of a cropped sheet. */
export const CROP_COLUMNS = 4;
/** Width of one whole-viewport frame on the sheet, in CSS pixels. */
export const FRAME_WIDTH = 400;
/** Width of one cropped frame on the sheet, in CSS pixels. */
export const CROP_FRAME_WIDTH = 600;
/** How far around the fleets a cropped frame reaches, in CSS pixels. */
export const CROP_PAD_PX = 160;
/** The captured stage: `/dev/units` is designed for this window. */
export const VIEWPORT = { width: 1600, height: 900 };
/** Where the servers are expected to be when `--base` is omitted. */
export const DEFAULT_BASE_URL = "http://127.0.0.1:5273";

/**
 * The `[...]` literal of `export const <name> ... = `, strings and comments skipped so a bracket
 * inside a label cannot end the array early.
 *
 * @param {string} source
 * @param {string} name
 * @returns {string}
 */
function extractArrayLiteral(source, name) {
  const marker = new RegExp(`(?:export\\s+)?const\\s+${name}\\b[^=]*=\\s*\\[`);
  const match = marker.exec(source);
  if (!match) throw new Error(`fx-sheets: no \`${name}\` array in ${pagePath()}`);
  const start = match.index + match[0].length - 1;
  let depth = 0;
  for (let index = start; index < source.length; index += 1) {
    const char = source[index];
    if (char === '"' || char === "'" || char === "`") {
      index = endOfString(source, index);
      continue;
    }
    if (char === "/" && source[index + 1] === "/") {
      const newline = source.indexOf("\n", index);
      if (newline < 0) break;
      index = newline;
      continue;
    }
    if (char === "/" && source[index + 1] === "*") {
      index = source.indexOf("*/", index) + 1;
      continue;
    }
    if (char === "[" || char === "{" || char === "(") depth += 1;
    else if (char === "]" || char === "}" || char === ")") {
      depth -= 1;
      if (depth === 0) return source.slice(start, index + 1);
    }
  }
  throw new Error(`fx-sheets: unterminated \`${name}\` array in ${pagePath()}`);
}

/**
 * Index of the closing quote of the string that opens at `start`.
 *
 * @param {string} source
 * @param {number} start
 * @returns {number}
 */
function endOfString(source, start) {
  const quote = source[start];
  for (let index = start + 1; index < source.length; index += 1) {
    if (source[index] === "\\") index += 1;
    else if (source[index] === quote) return index;
  }
  return source.length - 1;
}

/**
 * Every preview of `/dev/units`, read out of the page source.
 *
 * The literal is evaluated with the same `unitView` helper the page uses, so defaults
 * (`version: false`, `entry: false`, ...) come along with the entries and no flag is regexed out.
 * `looksOf` and the look tables are stubs: a sheet shows the `all` look of a view, so the single
 * look names are irrelevant here.
 *
 * @param {string} source the text of `DevUnitHardwarePage.tsx`
 * @returns {{ id: string, label: string, version: boolean, entry: boolean, afb: boolean }[]}
 */
export function parseUnitViews(source) {
  const literal = extractArrayLiteral(source, "UNIT_VIEWS");
  const unitView = (id, label, extra = {}) => ({
    id,
    label,
    version: false,
    entry: false,
    afb: false,
    units: null,
    ...extra,
  });
  const looksOf = () => null;
  const evaluate = new Function(
    "unitView",
    "looksOf",
    "INFANTRY",
    "DESTROYERS",
    "DOCKS",
    "CRUISERS",
    "HEAVY_SHIPS",
    "CARRIER_FIGHTER",
    `"use strict"; return (${literal});`,
  );
  const views = evaluate(unitView, looksOf, {}, {}, {}, {}, {}, {});
  if (!Array.isArray(views) || views.length === 0) {
    throw new Error(`fx-sheets: UNIT_VIEWS in ${pagePath()} evaluated to no views`);
  }
  return views.map(({ id, label, version, entry, afb }) => ({
    id: String(id),
    label: String(label),
    version: version === true,
    entry: entry === true,
    afb: afb === true,
  }));
}

/** The previews of `/dev/units` as the page declares them. */
export function readUnitViews() {
  return parseUnitViews(readFileSync(pagePath(), "utf8"));
}

/**
 * One preview to film: a view id, a card version and a mode.
 *
 * `version` is `"both"` for a view that ignores `?version=` (the map views show I and II in one
 * screenshot, so filming them twice would only duplicate the same frames). `entry` is only planned
 * for a view that reads `?entry=1`.
 *
 * @typedef {{ slug: string, view: { id: string, label: string, version: boolean, entry: boolean, afb: boolean }, version: "I" | "II" | "both", mode: "salvo" | "entry" }} FxSheet
 */

/**
 * Every preview a full run films, in menu order: version I, then its arrival, then II.
 *
 * @param {{ id: string, label: string, version: boolean, entry: boolean, afb: boolean }[]} views
 * @returns {FxSheet[]}
 */
export function sheetPlan(views) {
  /** @type {FxSheet[]} */
  const plan = [];
  for (const view of views) {
    const versions = view.version ? ["I", "II"] : ["both"];
    const modes = view.entry ? ["salvo", "entry"] : ["salvo"];
    for (const version of versions) {
      for (const mode of modes) {
        plan.push({ slug: `${view.id}-${version}-${mode}`, view, version, mode });
      }
    }
  }
  return plan;
}

/**
 * The `/dev/units` address of one preview.
 *
 * @param {string} base `http://127.0.0.1:<port>` of the Vite server
 * @param {FxSheet} sheet
 * @returns {string}
 */
export function sheetUrl(base, sheet) {
  const params = new URLSearchParams({ view: sheet.view.id });
  if (sheet.version !== "both") params.set("version", sheet.version === "I" ? "1" : "2");
  if (sheet.mode === "entry") params.set("entry", "1");
  return `${base.replace(/\/+$/, "")}/dev/units?${params.toString()}`;
}

/**
 * Screenshot times of one sheet: 0, 250, 500, ... up to and including `maxMs`.
 *
 * @param {number} maxMs
 * @returns {number[]}
 */
export function frameTimes(maxMs) {
  /** @type {number[]} */
  const times = [];
  for (let ms = 0; ms <= maxMs; ms += STEP_MS) times.push(ms);
  return times;
}

/**
 * How long one sheet runs.
 *
 * Cropped sheets stop early: 4 s is enough for a salvo, 6 s for an arrival - except a war sun
 * row, whose emergence needs the whole 11 s. A whole-viewport sheet keeps the original window.
 *
 * @param {"salvo" | "entry"} mode
 * @param {boolean} hasWarSun does the row hold `[data-base="ws"]`?
 * @param {boolean} [crop] cropped sheet (`units`) or whole viewport (`none`)
 * @returns {number}
 */
export function sheetMaxMs(mode, hasWarSun, crop = true) {
  if (mode === "salvo") return crop ? CROP_SALVO_MS : SALVO_MS;
  if (!crop) return ENTRY_MS;
  return hasWarSun ? ENTRY_MS : CROP_ENTRY_MS;
}

/**
 * File name of one sheet. A page with several battle rows numbers them (`-r1`, `-r2`, ...).
 *
 * @param {string} slug `<view>-<I|II|both>-<salvo|entry>`
 * @param {number} rowCount battle rows of the preview
 * @param {number} [rowIndex] 0-based row
 * @returns {string}
 */
export function sheetFileName(slug, rowCount, rowIndex = 0) {
  return `${slug}${rowCount > 1 ? `-r${rowIndex + 1}` : ""}.png`;
}

/**
 * The clip of one battle row: the union of its fleet boxes, expanded by `pad` and clamped to the
 * viewport. No fleet box (a map preview) means the whole viewport.
 *
 * @param {{ x: number, y: number, w: number, h: number }[]} formations
 * @param {number} [pad]
 * @param {{ width: number, height: number }} [viewport]
 * @returns {{ x: number, y: number, w: number, h: number }}
 */
export function cropRect(formations, pad = CROP_PAD_PX, viewport = VIEWPORT) {
  const whole = { x: 0, y: 0, w: viewport.width, h: viewport.height };
  if (!formations || formations.length === 0) return whole;
  let left = Infinity;
  let top = Infinity;
  let right = -Infinity;
  let bottom = -Infinity;
  for (const rect of formations) {
    if (!(rect.w > 0) || !(rect.h > 0)) continue;
    left = Math.min(left, rect.x);
    top = Math.min(top, rect.y);
    right = Math.max(right, rect.x + rect.w);
    bottom = Math.max(bottom, rect.y + rect.h);
  }
  if (!Number.isFinite(left)) return whole;
  const x = Math.max(0, Math.floor(left - pad));
  const y = Math.max(0, Math.floor(top - pad));
  return {
    x,
    y,
    w: Math.min(viewport.width, Math.ceil(right + pad)) - x,
    h: Math.min(viewport.height, Math.ceil(bottom + pad)) - y,
  };
}

/**
 * Battle rows of the page, in DOM order: the `[data-kind]` battle windows that hold fleets. Both
 * the showcased faction and its opponent sit in one window, so the union of their two
 * `[data-formation]` boxes (plus the padding) is the whole row.
 *
 * Runs in the browser.
 */
function pageRows() {
  return [...document.querySelectorAll("[data-kind]")]
    .filter((row) => row.querySelector("[data-formation]"))
    .map((row) => ({
      warSun: Boolean(row.querySelector('[data-base="ws"]')),
      formations: [...row.querySelectorAll("[data-formation]")].map((el) => {
        const rect = el.getBoundingClientRect();
        return { x: rect.left, y: rect.top, w: rect.width, h: rect.height };
      }),
    }));
}

/**
 * @param {string[]} argv
 * @returns {{ base: string, out: string, only: string | null, version: "I" | "II" | null, mode: "salvo" | "entry" | null, crop: "units" | "none" }}
 */
function parseArgs(argv) {
  /** @type {{ base: string, out: string, only: string | null, version: "I" | "II" | null, mode: "salvo" | "entry" | null, crop: "units" | "none" }} */
  const options = {
    base: DEFAULT_BASE_URL,
    out: defaultOutDir(),
    only: null,
    version: null,
    mode: null,
    crop: "units",
  };
  for (let index = 0; index < argv.length; index += 1) {
    const flag = argv[index];
    const value = argv[index + 1];
    if (flag === "--base" && value) {
      options.base = value;
      index += 1;
    } else if (flag === "--out" && value) {
      options.out = value;
      index += 1;
    } else if (flag === "--only" && value) {
      options.only = value;
      index += 1;
    } else if (flag === "--version" && value) {
      if (value !== "1" && value !== "2") throw new Error(`fx-sheets: --version takes 1 or 2, not "${value}"`);
      options.version = value === "1" ? "I" : "II";
      index += 1;
    } else if (flag === "--mode" && value) {
      if (value !== "salvo" && value !== "entry") {
        throw new Error(`fx-sheets: --mode takes salvo or entry, not "${value}"`);
      }
      options.mode = value;
      index += 1;
    } else if (flag === "--crop" && value) {
      if (value !== "units" && value !== "none") {
        throw new Error(`fx-sheets: --crop takes units or none, not "${value}"`);
      }
      options.crop = value;
      index += 1;
    } else if (flag === "--help" || flag === "-h") {
      console.log(
        [
          "fx-sheets - one contact sheet per /dev/units battle row",
          "",
          "  npm run fx:sheets -- [--base http://127.0.0.1:5363] [--out <dir>] [--crop units|none]",
          "                       [--only <viewId> [--version 1|2] [--mode entry|salvo]]",
          "",
          "Needs two servers (start them yourself, stop them after):",
          "  uv run python scripts/e2e_server.py --port 8163",
          "  CUSTODIAN_BACKEND=http://127.0.0.1:8163 npx vite --port 5363 --strictPort",
        ].join("\n"),
      );
      process.exit(0);
    } else {
      throw new Error(`fx-sheets: unknown argument "${flag}" (try --help)`);
    }
  }
  return options;
}

/**
 * Film one preview: navigate, wait for the page's ready signal, then screenshot on the cadence.
 *
 * The battle rows are read right after mount (to know which of them needs the long war sun window)
 * and measured again after the last frame - that is the box every cropped frame of the sheet uses.
 *
 * @param {import("@playwright/test").Page} page
 * @param {FxSheet} sheet
 * @param {{ base: string, crop: "units" | "none" }} options
 * @returns {Promise<{ frames: { ms: number, jpeg: Buffer }[], rows: { warSun: boolean, formations: { x: number, y: number, w: number, h: number }[] }[], maxMs: number }>}
 */
async function film(page, sheet, options) {
  await page.goto(sheetUrl(options.base, sheet), { waitUntil: "load", timeout: 60_000 });
  // The page documents `data-frozen` as "the frame is ready": two frames after mount.
  await page.waitForSelector("[data-frozen]", { timeout: 30_000 });
  const rows = options.crop === "units" ? await page.evaluate(pageRows) : [];
  const durations = rows.length > 0 ? rows.map((row) => row.warSun) : [false];
  const maxMs = Math.max(...durations.map((warSun) => sheetMaxMs(sheet.mode, warSun, options.crop === "units")));
  const started = Date.now();
  /** @type {{ ms: number, jpeg: Buffer }[]} */
  const frames = [];
  for (const target of frameTimes(maxMs)) {
    const wait = target - (Date.now() - started);
    if (wait > 0) await page.waitForTimeout(wait);
    const ms = Date.now() - started;
    // `animations: "allow"` (the default, spelled out): a live capture, never a freeze.
    // JPEG frames: encoding a 1600x900 PNG of this page costs ~500 ms - twice the 250 ms step -
    // while a quality-90 JPEG costs ~65 ms. The sheet itself is still written as PNG.
    const jpeg = await page.screenshot({ type: "jpeg", quality: 90, animations: "allow", caret: "hide" });
    frames.push({ ms, jpeg });
  }
  // Ships are home now: measure the row boxes once, for every frame of the sheet.
  const measured = options.crop === "units" ? await page.evaluate(pageRows) : rows;
  return { frames, rows: measured.length ? measured : rows, maxMs };
}

/**
 * One cell of the grid: the whole viewport scaled down, or the row's clip cut out of it.
 *
 * @param {{ ms: number, jpeg: Buffer }} frame
 * @param {{ x: number, y: number, w: number, h: number } | null} box
 * @param {number} width width of the cell, in CSS pixels
 * @returns {string}
 */
function frameCell(frame, box, width) {
  const source = `data:image/jpeg;base64,${frame.jpeg.toString("base64")}`;
  const caption = `<figcaption>${frame.ms} ms</figcaption>`;
  if (!box) {
    return `<figure><img class="full" style="width:${width}px" src="${source}" alt="${frame.ms} ms">${caption}</figure>`;
  }
  const scale = width / box.w;
  const left = Math.round(-box.x * scale);
  const top = Math.round(-box.y * scale);
  const height = Math.round(box.h * scale);
  return `<figure><div class="crop" style="width:${width}px;height:${height}px"><img style="width:${Math.round(VIEWPORT.width * scale)}px;height:${Math.round(VIEWPORT.height * scale)}px;left:${left}px;top:${top}px" src="${source}" alt="${frame.ms} ms"></div>${caption}</figure>`;
}

/**
 * The HTML of one contact sheet. Frames go in as data URLs, so the page is self-contained and no
 * temp file can go missing under the browser.
 *
 * @param {{ sheet: FxSheet, url: string, frames: { ms: number, jpeg: Buffer }[], box: { x: number, y: number, w: number, h: number } | null, row: number, rowCount: number, maxMs: number, crop: boolean }} sheet
 * @returns {string}
 */
function sheetHtml({ sheet, url, frames, box, row, rowCount, maxMs, crop }) {
  const columns = Math.min(crop ? CROP_COLUMNS : SHEET_COLUMNS, frames.length);
  const width = crop ? CROP_FRAME_WIDTH : FRAME_WIDTH;
  const cells = frames.map((frame) => frameCell(frame, box, width)).join("\n");
  const parts = [
    sheet.version === "both" ? "I and II in one frame" : `version ${sheet.version}`,
    sheet.mode === "entry" ? "entrance" : "salvo",
  ];
  if (rowCount > 1) parts.push(`row ${row + 1}/${rowCount}`);
  parts.push(crop ? `crop ${box ? `${box.x},${box.y} ${box.w}x${box.h}` : "whole viewport"}` : "whole viewport");
  parts.push(`${frames.length} frames, ${STEP_MS} ms step, 0-${maxMs} ms`);
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>${sheet.slug}${rowCount > 1 ? `-r${row + 1}` : ""}</title><style>
  * { box-sizing: border-box; }
  body { margin: 0; padding: 18px 20px 24px; background: #0b0f17; color: #e6edf7;
         font: 14px/1.45 "IBM Plex Sans", "Segoe UI", sans-serif; }
  h1 { margin: 0 0 2px; font-size: 22px; letter-spacing: 0.01em; }
  .sub { margin: 0 0 14px; color: #8ea0b8; font: 12px/1.5 "IBM Plex Mono", Consolas, monospace; }
  .sub b { color: #cfdcee; font-weight: 600; }
  .grid { display: grid; grid-template-columns: repeat(${columns}, ${width}px); gap: 14px 14px; }
  figure { margin: 0; }
  img { display: block; }
  img.full { height: auto; border: 1px solid #26303d; background: #05070c; }
  .crop { position: relative; overflow: hidden; border: 1px solid #26303d; background: #05070c; }
  .crop img { position: absolute; max-width: none; }
  figcaption { margin-top: 3px; color: #9fb2ca; font: 12px/1.3 "IBM Plex Mono", Consolas, monospace; }
</style></head><body>
<h1>${sheet.view.label}</h1>
<p class="sub">${sheet.slug}${rowCount > 1 ? `-r${row + 1}` : ""} &middot; ${parts.map((part) => (part === "entrance" || part === "salvo" ? `<b>${part}</b>` : part)).join(" &middot; ")} &middot; ${url}</p>
<div class="grid">
${cells}
</div></body></html>`;
}

/**
 * Render one contact sheet in the same browser and screenshot it.
 *
 * @param {import("@playwright/test").Page} sheetPage
 * @param {Parameters<typeof sheetHtml>[0]} sheet
 * @returns {Promise<Buffer>}
 */
async function compose(sheetPage, sheet) {
  await sheetPage.setContent(sheetHtml(sheet), { waitUntil: "load" });
  await sheetPage.evaluate(() =>
    Promise.all([document.fonts.ready, ...[...document.images].map((image) => image.decode().catch(() => undefined))]),
  );
  return sheetPage.screenshot({ type: "png", animations: "allow", fullPage: true });
}

/**
 * `index.html` - one screen listing every sheet of the run, plus what produced it.
 *
 * @param {{ base: string, out: string, crop: string, seconds: number, rows: { sheet: FxSheet, file: string, row: number, rowCount: number, frames: number, lastMs: number, box: { x: number, y: number, w: number, h: number } | null }[] }} run
 * @returns {string}
 */
function indexHtml(run) {
  const cards = run.rows
    .map((entry) => {
      const name = entry.file.replace(/\.png$/, "");
      const where = entry.rowCount > 1 ? ` &middot; row ${entry.row + 1}/${entry.rowCount}` : "";
      const crop = entry.box ? ` &middot; crop ${entry.box.w}&times;${entry.box.h}` : "";
      return `<a class="card" href="./${entry.file}">
  <img src="./${entry.file}" alt="${name}">
  <span class="name">${name}</span>
  <span class="meta">${entry.sheet.view.label}${where}${crop} &middot; ${entry.frames} frames &rarr; ${entry.lastMs} ms</span>
</a>`;
    })
    .join("\n");
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>/dev/units frame audit</title><style>
  * { box-sizing: border-box; }
  body { margin: 0; padding: 22px 24px 40px; background: #0b0f17; color: #e6edf7;
         font: 14px/1.5 "IBM Plex Sans", "Segoe UI", sans-serif; }
  h1 { margin: 0 0 4px; font-size: 24px; }
  .sub { margin: 0 0 20px; color: #8ea0b8; font: 12px/1.6 "IBM Plex Mono", Consolas, monospace; }
  .sub b { color: #cfdcee; font-weight: 600; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(420px, 1fr)); gap: 18px 18px; }
  .card { display: block; text-decoration: none; color: inherit; }
  .card img { display: block; width: 100%; height: auto; border: 1px solid #26303d; background: #05070c; }
  .name { display: block; margin-top: 5px; font: 600 13px/1.4 "IBM Plex Mono", Consolas, monospace; color: #dbe7f6; }
  .meta { display: block; color: #8ea0b8; font: 12px/1.4 "IBM Plex Sans", "Segoe UI", sans-serif; }
</style></head><body>
<h1>/dev/units frame audit</h1>
<p class="sub">
  <b>${run.rows.length}</b> sheets &middot; ${STEP_MS} ms step &middot; salvo ${run.crop === "units" ? CROP_SALVO_MS : SALVO_MS} ms,
  entrance ${run.crop === "units" ? `${CROP_ENTRY_MS} ms (${ENTRY_MS} ms with a war sun)` : `${ENTRY_MS} ms`} &middot;
  crop <b>${run.crop}</b> &middot; viewport 1600&times;900<br>
  base <b>${run.base}</b> &middot; ${new Date().toISOString()} &middot; run <b>${(run.seconds / 60).toFixed(1)} min</b><br>
  npm run fx:sheets -- --base ${run.base} --crop ${run.crop} --out ${run.out}
</p>
<div class="grid">
${cards}
</div></body></html>`;
}

/** The tool's one entry point; `import` of this module (the vitest guard) never runs it. */
async function main() {
  const options = parseArgs(process.argv.slice(2));
  const views = readUnitViews();
  const planned = sheetPlan(views)
    .filter((sheet) => !options.only || sheet.view.id === options.only)
    .filter((sheet) => !options.version || sheet.version === options.version)
    .filter((sheet) => !options.mode || sheet.mode === options.mode);
  if (planned.length === 0) {
    const wanted = [options.only, options.version && `version ${options.version}`, options.mode]
      .filter(Boolean)
      .join(" + ");
    throw new Error(
      `fx-sheets: nothing matches ${wanted || "the filters"} (views: ${views.map((view) => view.id).join(", ")})`,
    );
  }

  const probe = await fetch(`${options.base.replace(/\/+$/, "")}/dev/units`).catch((error) => {
    throw new Error(`fx-sheets: cannot reach ${options.base} (${String(error)}). Start the two servers first - see --help.`);
  });
  if (!probe.ok) throw new Error(`fx-sheets: ${options.base}/dev/units answered HTTP ${probe.status}`);

  const outDir = options.out;
  await mkdir(outDir, { recursive: true });

  const { chromium } = await import("@playwright/test");
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: VIEWPORT, deviceScaleFactor: 1 });
  const sheetPage = await browser.newPage({
    viewport: { width: CROP_COLUMNS * (CROP_FRAME_WIDTH + 14) + 60, height: 900 },
  });
  const started = Date.now();
  /** @type {Parameters<typeof indexHtml>[0]["rows"]} */
  const written = [];
  let preview = 0;
  try {
    for (const sheet of planned) {
      preview += 1;
      const previewStarted = Date.now();
      const { frames, rows, maxMs } = await film(page, sheet, options);
      const rowCount = rows.length > 0 ? rows.length : 1;
      const files = [];
      for (let row = 0; row < rowCount; row += 1) {
        const box = rows.length > 0 ? cropRect(rows[row].formations) : null;
        // Each row keeps the frames up to its own window (a war sun row runs longer than its sibling).
        const rowMax = rows.length > 0 ? sheetMaxMs(sheet.mode, rows[row].warSun, options.crop === "units") : maxMs;
        const rowFrames = frames.slice(0, frameTimes(rowMax).length);
        const file = sheetFileName(sheet.slug, rowCount, row);
        const png = await compose(sheetPage, {
          sheet,
          url: sheetUrl(options.base, sheet),
          frames: rowFrames,
          box,
          row,
          rowCount,
          maxMs: rowMax,
          crop: options.crop === "units",
        });
        await writeFile(join(outDir, file), png);
        written.push({
          sheet,
          file,
          row,
          rowCount,
          frames: rowFrames.length,
          lastMs: rowFrames[rowFrames.length - 1].ms,
          box,
        });
        files.push(file);
      }
      const seconds = ((Date.now() - previewStarted) / 1000).toFixed(1);
      console.log(
        `[fx-sheets] ${preview}/${planned.length} ${sheet.slug} (${files.length} sheet${files.length === 1 ? "" : "s"}, ${seconds}s) -> ${files.join(", ")}`,
      );
    }
  } finally {
    await browser.close();
  }

  const seconds = (Date.now() - started) / 1000;
  await writeFile(
    join(outDir, "index.html"),
    indexHtml({ base: options.base, out: outDir, crop: options.crop, seconds, rows: written }),
    "utf8",
  );
  console.log(`[fx-sheets] ${written.length} sheets in ${(seconds / 60).toFixed(1)} min -> ${outDir}`);
  console.log(`[fx-sheets] open ${join(outDir, "index.html")}`);
}

// Run only as a program; the vitest guard imports the parser and the sheet plan.
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((error) => {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  });
}
