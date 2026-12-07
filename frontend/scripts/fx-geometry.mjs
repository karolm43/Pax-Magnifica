#!/usr/bin/env node
/**
 * fx-geometry - measure where every `/dev/units` effect is drawn relative to its ship (T-0167).
 *
 * The contact sheets of T-0163 show *that* something is off; this tool says *what* and *by how much*:
 *
 *   off-hull shot     a beam/muzzle whose start point lies > 24 px outside every hull of the side
 *                     that fired it (the bolt carries the faction attribute, e.g. `data-ca="se:2"`,
 *                     so the firing side is the ships with the same attribute)
 *   off-centre part   an entrance/aura host (`.pwsFx`, `.exoFx`, `.caFx`, ... `.corona`,
 *                     `.pwsContain`) or its visible `::before`/`::after` whose centre is more than
 *                     20 % of the sprite size away from the sprite's centre
 *   hard edge         a painted rectangle with no rounding, mask or clip, and a clip
 *                     (`overflow: hidden`, `clip-path: inset(...)`) that cuts a visible child -
 *                     a glowing sprite revealed inside a straight-edged box
 *   stray glow        an effect part visible on > 90 % of the frames whose centre is outside every
 *                     ship box (a leftover glow floating beside a fleet)
 *
 * It films nothing: it walks the same previews as `fx-sheets.mjs` (list read from `UNIT_VIEWS`), samples
 * the live DOM every 100 ms (salvo 0-4000 ms, entrance 0-6000 ms, 0-11000 ms when the row holds a war
 * sun) and writes `report.md` + `report.json`. Samples carry the DOM geometry only; every verdict is
 * computed here, so the rules are unit-tested in `src/pages/fxGeometryViews.test.ts`.
 *
 * The tool starts nothing itself. Two servers (stop them afterwards):
 *
 *   uv run python scripts/e2e_server.py --port 8167
 *   CUSTODIAN_BACKEND=http://127.0.0.1:8167 npx vite --port 5367 --strictPort
 *   npm run fx:geometry -- --base http://127.0.0.1:5367
 *
 * Flags: `--base`, `--out` (default `frontend/test-results/fx-geometry/`), `--only <viewId>` with
 * `--version 1|2`, `--mode entry|salvo`, and `--raw <file>` to keep every sample as JSON.
 */
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { STEP_MS, parseUnitViews, readUnitViews, sheetPlan, sheetUrl } from "./fx-sheets.mjs";

/** Sample cadence: 10 Hz is enough for a 0.3-0.4 s beam and keeps the payload small. */
export const SAMPLE_MS = 100;
/** Last sample of a salvo preview (the volley lands well inside 4 s). */
export const SALVO_MS = 4000;
/** Last sample of an entrance preview. */
export const ENTRY_MS = 6000;
/** Last sample of an entrance preview whose row holds a war sun (the emergence is ~10.4 s). */
export const WAR_SUN_ENTRY_MS = 11000;
/** A shot is off-hull when its start point is this far outside the firing side's hull box. */
export const SHOT_TOLERANCE_PX = 24;
/** An effect part is off-centre when it is this fraction of the sprite away from the sprite centre. */
export const CENTRE_TOLERANCE = 0.2;
/** A part that is visible on more frames than this is "persistent". */
export const PERSISTENT_SHARE = 0.9;
/** Visible pixels: below this the element is transparent for our purposes. */
export const OPACITY_FLOOR = 0.05;
/** Where the servers are expected to be when `--base` is omitted. */
export const DEFAULT_BASE_URL = "http://127.0.0.1:5273";
/** `frontend/test-results/fx-geometry/`. */
function defaultOutDir() {
  const url = new URL("../test-results/fx-geometry/", import.meta.url);
  return url.protocol === "file:"
    ? fileURLToPath(url)
    : join(process.cwd(), "test-results", "fx-geometry");
}

/**
 * Effect parts in the ship subtree we judge against the sprite: any `*Fx` host (the entrance/aura
 * hosts are named `<unit>Fx` in `BattleOverlay.module.css`) plus the war sun's own parts.
 * `emerge`/`portal`/`engine`/`wake` are deliberately off-centre (the reveal box, the rear aperture,
 * the stern), so they are not in this set.
 */
const PART_CLASS = /^(?:[a-z0-9]+Fx|corona|coronaRing|pwsContain)$/;

/**
 * Parts whose offset is intended, with the ticket that introduced it. A part listed here is measured
 * and reported but never flagged as off-centre.
 */
export const INTENDED_OFFSETS = [
  { match: /^coronaRing$/, ticket: "T-0145", reason: "the ring spins around the corona, wider than the sprite" },
];

/**
 * Faction attributes a bolt carries. The value names the unit look (`se:2`), and the ships of the
 * firing side carry the same attribute with the same value.
 */
const FACTION_ATTRS = [
  "data-base",
  "data-proto",
  "data-sdn",
  "data-inf",
  "data-dd",
  "data-ca",
  "data-pd",
  "data-exo",
  "data-cv",
  "data-hcf",
  "data-heavy",
];

/** @typedef {{ x: number, y: number, w: number, h: number }} Box */

/**
 * @param {Box} rect
 * @returns {{ x: number, y: number }}
 */
export function centreOf(rect) {
  return { x: rect.x + rect.w / 2, y: rect.y + rect.h / 2 };
}

/**
 * Distance from a point to a box: 0 inside, otherwise the gap to the nearest edge.
 *
 * @param {{ x: number, y: number }} point
 * @param {Box} box
 * @returns {number}
 */
export function distanceToBox(point, box) {
  const dx = Math.max(box.x - point.x, 0, point.x - (box.x + box.w));
  const dy = Math.max(box.y - point.y, 0, point.y - (box.y + box.h));
  return Math.hypot(dx, dy);
}

/**
 * How far a part's centre is from the sprite centre, in units of the sprite size.
 *
 * @param {Box} part
 * @param {Box} sprite
 * @returns {{ dx: number, dy: number, limitX: number, limitY: number, off: boolean }}
 */
export function centreOffset(part, sprite) {
  const a = centreOf(part);
  const b = centreOf(sprite);
  const dx = a.x - b.x;
  const dy = a.y - b.y;
  const limitX = sprite.w * CENTRE_TOLERANCE;
  const limitY = sprite.h * CENTRE_TOLERANCE;
  return { dx, dy, limitX, limitY, off: Math.abs(dx) > limitX || Math.abs(dy) > limitY };
}

/**
 * `clip-path: inset(top right bottom left)` (percentages of the element box) as an absolute box.
 * Returns `null` for `none`, for `inset(0)` (nothing is cut) and for shapes we do not model.
 *
 * @param {string} clip
 * @param {Box} box
 * @returns {Box | null}
 */
export function insetBox(clip, box) {
  const match = /^inset\(\s*([^)]*)\)/.exec(String(clip ?? "").trim());
  if (!match) return null;
  const parts = match[1].replace(/\bround\b.*$/, "").trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return null;
  const value = (token, size) => {
    const number = Number.parseFloat(token);
    if (!Number.isFinite(number)) return 0;
    return token.endsWith("%") ? (number / 100) * size : number;
  };
  const [top, right = top, bottom = top, left = right] = parts;
  const x = box.x + value(left, box.w);
  const y = box.y + value(top, box.h);
  const w = box.w - value(left, box.w) - value(right, box.w);
  const h = box.h - value(top, box.h) - value(bottom, box.h);
  // A full-box inset cuts nothing.
  if (Math.abs(x - box.x) < 1 && Math.abs(y - box.y) < 1 && Math.abs(w - box.w) < 1 && Math.abs(h - box.h) < 1) {
    return null;
  }
  return { x, y, w, h };
}

/**
 * Does a box stick out of a clip by more than `slack` pixels?
 *
 * @param {Box} child
 * @param {Box} clip
 * @param {number} [slack]
 * @returns {number} how far it sticks out (0 when inside)
 */
export function overflowOf(child, clip, slack = 2) {
  const left = clip.x - child.x;
  const top = clip.y - child.y;
  const right = child.x + child.w - (clip.x + clip.w);
  const bottom = child.y + child.h - (clip.y + clip.h);
  return Math.max(0, left - slack, top - slack, right - slack, bottom - slack);
}

/**
 * The side that fired a bolt: the ships carrying the bolt's faction attribute with the same value.
 * Falls back to every ship when the bolt names no look we can match.
 *
 * @param {Record<string, string>} boltAttrs
 * @param {{ id: string, side: string, attrs: Record<string, string>, hull: Box }[]} ships
 * @returns {typeof ships}
 */
export function shootersOf(boltAttrs, ships) {
  const matches = ships.filter((ship) =>
    FACTION_ATTRS.some((name) => boltAttrs[name] && ship.attrs[name] === boltAttrs[name]),
  );
  return matches.length > 0 ? matches : ships;
}

/**
 * Samples of one preview, read out of the live DOM.
 *
 * Runs in the browser. Returns plain geometry: ships with their hull and sprite boxes, effect hosts
 * with their visible pseudo-elements, painted rectangles, clipping hosts with their children, and the
 * bolts of the volley layer (a beam's start is its untransformed rod origin - `.beam` rotates about
 * `0 0`, so the layout position is the muzzle point).
 */
function sampleScene() {
  // Inlined: `page.evaluate` serializes this function alone, module scope is not in the browser.
  const PART_CLASS = /^(?:[a-z0-9]+Fx|corona|coronaRing|pwsContain)$/;
  // Persistent glows the ticket names explicitly ("like the glow under the Saturn Engine"): they are
  // measured for the stray-glow check, not for the sprite-centre check.
  const GLOW_CLASS = /(?:glow|aura|wake|halo|shine|spot)/i;
  const float = (value) => Number.parseFloat(value) || 0;
  // Dev CSS modules expose classes as `_beam_5i1b9_3979`: strip the hash and the leading marker.
  const short = (name) =>
    typeof name === "string" ? name.replace(/^_+/, "").replace(/_[a-z0-9]+_\d+$/i, "") : "";
  const box = (el) => {
    const r = el.getBoundingClientRect();
    return { x: r.x, y: r.y, w: r.width, h: r.height };
  };
  const visibleOpacity = (el) => {
    let opacity = 1;
    for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (style.display === "none" || style.visibility === "hidden") return 0;
      opacity *= float(style.opacity);
      if (opacity < 0.02) return 0;
    }
    return opacity;
  };
  const pseudo = (el, which) => {
    const style = getComputedStyle(el, which);
    if (style.content === "none" || style.content === "normal") return null;
    const host = box(el);
    const left = float(style.left);
    const top = float(style.top);
    const width = float(style.width);
    const height = float(style.height);
    return {
      left,
      top,
      w: width,
      h: height,
      opacity: float(style.opacity),
      radius: style.borderRadius,
      mask: style.maskImage !== "none" || style.webkitMaskImage !== "none" ? "mask" : "none",
      clip: style.clipPath,
      background: style.backgroundColor,
      backgroundImage: style.backgroundImage,
      // The pseudo is positioned inside the host's padding box; the centre is what we judge, and a
      // rotation (e.g. the 45deg gantry) keeps it.
      box: { x: host.x + left, y: host.y + top, w: width, h: height },
    };
  };
  const shipNodes = [...document.querySelectorAll("[data-ship-base]")];
  const rowNodes = [...document.querySelectorAll("[data-kind]")].filter((row) => row.querySelector("[data-formation]"));
  const ships = shipNodes.map((el) => {
    const data = {};
    for (const attribute of el.attributes) if (attribute.name.startsWith("data-")) data[attribute.name] = attribute.value;
    const hull = el.querySelector('[class*="_hull_"]') ?? el.querySelector('[class*="unit-sprite"]') ?? el;
    const sprite = el.querySelector('[class*="unit-sprite"]') ?? el.querySelector('[class*="_shipSprite_"]') ?? hull;
    // A view with several rows repeats `data-ship-id`: the row keeps ids unique.
    const row = rowNodes.indexOf(el.closest("[data-kind]"));
    return {
      id: `r${row < 0 ? 0 : row}:${data["data-ship-id"] ?? "ship"}@${data["data-ship-side"] ?? "?"}`,
      side: data["data-ship-side"] ?? data["data-side"] ?? "?",
      base: data["data-ship-base"] ?? "?",
      attrs: data,
      box: box(el),
      hull: box(hull),
      sprite: box(sprite),
      opacity: visibleOpacity(el),
    };
  });

  const parts = [];
  const painted = [];
  const clippers = [];
  for (const node of shipNodes) {
    const row = rowNodes.indexOf(node.closest("[data-kind]"));
    const data = `r${row < 0 ? 0 : row}:${node.getAttribute("data-ship-id")}@${node.getAttribute("data-ship-side")}`;
    const seen = new Map();
    for (const el of node.querySelectorAll("*")) {
      const name = short(el.className);
      if (!name) continue;
      const ordinal = seen.get(name) ?? 0;
      seen.set(name, ordinal + 1);
      const style = getComputedStyle(el);
      const opacity = visibleOpacity(el);
      const own = box(el);
      const radius = style.borderRadius;
      const mask = style.maskImage !== "none" || style.webkitMaskImage !== "none" ? "mask" : "none";
      const clip = style.clipPath;
      const rounded = radius !== "0px" && radius !== "";
      const background = style.backgroundColor;
      const backgroundImage = style.backgroundImage;
      const hasPaint =
        !/^rgba?\(0, 0, 0, 0\)$/.test(background) || backgroundImage !== "none";
      const key = `${data}|${name}|${ordinal}`;

      const before = pseudo(el, "::before");
      const after = pseudo(el, "::after");
      const paintedPseudo = [before, after].some(
        (info) => info && info.opacity > 0.05 && info.w > 4 && info.h > 4,
      );
      const isFx = PART_CLASS.test(name);
      if (isFx || GLOW_CLASS.test(name)) {
        // An effect host is usually transparent itself; it is visible when a pseudo-element paints.
        const ownPaint = hasPaint ? opacity : 0;
        parts.push({
          key,
          ship: data,
          cls: name,
          kind: isFx ? "fx" : "glow",
          box: own,
          opacity: opacity <= 0.05 ? 0 : Math.max(ownPaint, paintedPseudo ? 1 : 0),
          before,
          after,
        });
      }
      if (hasPaint && !rounded && mask === "none" && clip === "none" && opacity > 0.05 && own.w * own.h > 400) {
        painted.push({
          ship: data,
          cls: name,
          box: own,
          opacity,
          background,
          backgroundImage: backgroundImage.slice(0, 80),
          filter: style.filter !== "none" || style.backdropFilter !== "none" ? "filter" : "none",
        });
      }
      const clipped = clip !== "none" || style.overflow !== "visible";
      if (clipped && opacity > 0.05 && el.children.length > 0) {
        clippers.push({
          ship: data,
          cls: name,
          box: own,
          clip,
          overflow: style.overflow,
          children: [...el.children].slice(0, 8).map((child) => ({ cls: short(child.className) || child.tagName.toLowerCase(), box: box(child), opacity: visibleOpacity(child) })),
        });
      }
    }
  }

  const layer = document.querySelector('[class*="volleyLayer"]');
  const bolts = [];
  if (layer) {
    const layerBox = box(layer);
    const nodes = [...layer.querySelectorAll("span")].filter((el) =>
      /^(?:beam|muzzle|impact|missile|prominence|blast|crater)$/.test(short(el.className)),
    );
    for (const el of nodes) {
      const name = short(el.className);
      const data = {};
      for (const attribute of el.attributes) if (attribute.name.startsWith("data-")) data[attribute.name] = attribute.value;
      const rect = box(el);
      // A `.beam` is an invisible rod (`height: 0`) with animated children; it is visible when one of
      // them is. A muzzle/impact/blob paints itself.
      const paints = [...el.children]
        .map((child) => ({ opacity: visibleOpacity(child), box: box(child) }))
        .filter((child) => child.box.w > 2 && child.box.h > 2);
      const opacity = paints.length > 0 ? Math.max(...paints.map((child) => child.opacity)) : visibleOpacity(el);
      const start =
        name === "beam"
          ? { x: (el.offsetParent ? box(el.offsetParent).x : layerBox.x) + el.offsetLeft, y: (el.offsetParent ? box(el.offsetParent).y : layerBox.y) + el.offsetTop }
          : { x: rect.x + rect.w / 2, y: rect.y + rect.h / 2 };
      bolts.push({ index: bolts.length, cls: name, attrs: data, box: rect, start, opacity });
    }
  }
  return { ships, parts, painted, clippers, bolts };
}

/**
 * The verdicts of one sample. Pure: takes the DOM geometry, returns the findings.
 *
 * @param {{ ships: any[], parts: any[], painted: any[], clippers: any[], bolts: any[] }} scene
 * @param {number} ms
 * @param {{ seenBolts: Set<string> }} state
 * @returns {{ type: string, ms: number, unit: string, side: string, element: string, detail: string, numbers: Record<string, number> }[]}
 */
export function judgeSample(scene, ms, state) {
  const findings = [];
  const hulls = scene.ships.map((ship) => ({ ...ship, hull: ship.hull }));

  // a) every beam/muzzle at its first visible frame must start on its shooter's hull
  for (const bolt of scene.bolts) {
    if (bolt.cls !== "beam" && bolt.cls !== "muzzle") continue;
    if (bolt.opacity <= OPACITY_FLOOR) continue;
    const key = `${bolt.index}|${bolt.cls}|${JSON.stringify(bolt.attrs)}`;
    if (state.seenBolts.has(key)) continue;
    state.seenBolts.add(key);
    const shooters = shootersOf(bolt.attrs, hulls);
    if (shooters.length === 0) continue;
    let nearest = null;
    for (const ship of shooters) {
      const distance = distanceToBox(bolt.start, ship.hull);
      if (!nearest || distance < nearest.distance) nearest = { ship, distance };
    }
    if (nearest && nearest.distance > SHOT_TOLERANCE_PX) {
      findings.push({
        type: "off-hull shot",
        ms,
        unit: nearest.ship.id,
        side: nearest.ship.side,
        element: `${bolt.cls}${describeLook(bolt.attrs)}`,
        detail: `${bolt.cls} starts ${Math.round(nearest.distance)} px outside the nearest ${nearest.ship.side} hull`,
        numbers: { distance: Math.round(nearest.distance), x: Math.round(bolt.start.x), y: Math.round(bolt.start.y) },
      });
    }
  }

  // b) entrance/aura parts must sit on the sprite
  for (const ship of scene.ships) {
    for (const part of scene.parts) {
      if (part.kind !== "fx") continue;
      if (!part.ship.startsWith(`${ship.id}`) || part.opacity <= OPACITY_FLOOR) continue;
      const intended = INTENDED_OFFSETS.find((entry) => entry.match.test(part.cls));
      const pieces = [{ name: part.cls, box: part.box }];
      for (const [edge, info] of [["::before", part.before], ["::after", part.after]]) {
        if (info && info.opacity > OPACITY_FLOOR && info.w > 4 && info.h > 4) {
          pieces.push({ name: `${part.cls}${edge}`, box: info.box });
        }
      }
      for (const piece of pieces) {
        const offset = centreOffset(piece.box, ship.sprite);
        if (offset.off && !intended) {
          findings.push({
            type: "off-centre part",
            ms,
            unit: ship.id,
            side: ship.side,
            element: piece.name,
            detail: `centre ${Math.round(offset.dx)} px right / ${Math.round(offset.dy)} px down of the sprite (limit ${Math.round(offset.limitX)} x ${Math.round(offset.limitY)} px)`,
            numbers: { dx: Math.round(offset.dx), dy: Math.round(offset.dy) },
          });
        }
      }
    }
  }

  // c) hard edges: painted rectangles, and clips that cut a visible child
  for (const item of scene.painted) {
    const match = /^rgba?\(([^)]+)\)$/.exec(item.background.trim());
    const channels = match ? match[1].split(",").map((part) => Number.parseFloat(part)) : [];
    const alpha = channels.length > 3 ? channels[3] : channels.length === 3 ? 1 : 0;
    const gradient = /(linear|conic|radial)-gradient/.test(item.backgroundImage);
    if (alpha <= 0.3 && !(gradient && item.box.w >= 40 && item.box.h >= 40)) continue;
    findings.push({
      type: "hard edge",
      ms,
      unit: item.ship,
      side: "",
      element: item.cls,
      detail: `painted box ${Math.round(item.box.w)}x${Math.round(item.box.h)} with square corners and no mask`,
      numbers: { w: Math.round(item.box.w), h: Math.round(item.box.h) },
    });
  }
  for (const clip of scene.clippers) {
    const clipBox = insetBox(clip.clip, clip.box);
    if (!clipBox) continue;
    for (const child of clip.children) {
      const over = overflowOf(child.box, clipBox);
      if (over <= 0 || child.opacity <= OPACITY_FLOOR) continue;
      findings.push({
        type: "hard edge",
        ms,
        unit: clip.ship,
        side: "",
        element: `${clip.cls} > ${child.cls}`,
        detail: `clip cuts ${Math.round(over)} px off a visible child (${String(clip.clip).slice(0, 40)})`,
        numbers: { cut: Math.round(over) },
      });
    }
  }
  return findings;
}

/**
 * `[data-ca="se:2"][data-hit]` -> ` [laser ca=se:2 hit]`: the bolt's look and mode for the report.
 *
 * @param {Record<string, string>} attrs
 * @returns {string}
 */
function describeLook(attrs) {
  const parts = [];
  if (attrs["data-kind"]) parts.push(attrs["data-kind"]);
  for (const name of FACTION_ATTRS) if (attrs[name]) parts.push(`${name.replace("data-", "")}=${attrs[name]}`);
  for (const name of ["data-hit", "data-off-hull", "data-strafe", "data-orbital", "data-afb", "data-ground", "data-heavy"]) {
    if (attrs[name] !== undefined) parts.push(name.replace("data-", ""));
  }
  return parts.length > 0 ? ` [${parts.join(" ")}]` : "";
}

/**
 * Aggregate a finding stream: one row per preview + problem + element + unit, with the span of time
 * and the worst number, so a 4 s clip becomes one line instead of forty.
 *
 * @param {string} preview
 * @param {{ type: string, ms: number, unit: string, side: string, element: string, detail: string, numbers: Record<string, number> }[]} findings
 */
export function groupFindings(preview, findings) {
  const groups = new Map();
  for (const finding of findings) {
    const key = `${finding.type}|${finding.element}|${finding.unit}`;
    const group = groups.get(key);
    if (!group) {
      groups.set(key, { preview, ...finding, firstMs: finding.ms, lastMs: finding.ms, count: 1 });
      continue;
    }
    group.firstMs = Math.min(group.firstMs, finding.ms);
    group.lastMs = Math.max(group.lastMs, finding.ms);
    group.count += 1;
    // Keep the worst geometry we saw.
    const worst = Math.max(
      Math.abs(finding.numbers.distance ?? 0),
      Math.abs(finding.numbers.dx ?? 0) + Math.abs(finding.numbers.dy ?? 0),
      Math.abs(finding.numbers.cut ?? 0),
    );
    const previous = Math.max(
      Math.abs(group.numbers.distance ?? 0),
      Math.abs(group.numbers.dx ?? 0) + Math.abs(group.numbers.dy ?? 0),
      Math.abs(group.numbers.cut ?? 0),
    );
    if (worst > previous) {
      group.numbers = finding.numbers;
      group.detail = finding.detail;
    }
  }
  return [...groups.values()].sort(
    (a, b) => a.firstMs - b.firstMs || a.type.localeCompare(b.type) || a.element.localeCompare(b.element),
  );
}

/**
 * @param {string[]} argv
 */
function parseArgs(argv) {
  const options = {
    base: DEFAULT_BASE_URL,
    out: defaultOutDir(),
    only: /** @type {string | null} */ (null),
    version: /** @type {"I" | "II" | null} */ (null),
    mode: /** @type {"salvo" | "entry" | null} */ (null),
    raw: /** @type {string | null} */ (null),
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
      if (value !== "1" && value !== "2") throw new Error(`fx-geometry: --version takes 1 or 2, not "${value}"`);
      options.version = value === "1" ? "I" : "II";
      index += 1;
    } else if (flag === "--mode" && value) {
      if (value !== "salvo" && value !== "entry") throw new Error(`fx-geometry: --mode takes salvo or entry, not "${value}"`);
      options.mode = value;
      index += 1;
    } else if (flag === "--raw" && value) {
      options.raw = value;
      index += 1;
    } else if (flag === "--help" || flag === "-h") {
      console.log(
        [
          "fx-geometry - measure where /dev/units effects are drawn relative to their ships",
          "",
          "  npm run fx:geometry -- [--base http://127.0.0.1:5367] [--out <dir>]",
          "                       [--only <viewId> [--version 1|2] [--mode entry|salvo]] [--raw <file>]",
          "",
          "Needs two servers (start them yourself, stop them after):",
          "  uv run python scripts/e2e_server.py --port 8167",
          "  CUSTODIAN_BACKEND=http://127.0.0.1:8167 npx vite --port 5367 --strictPort",
        ].join("\n"),
      );
      process.exit(0);
    } else {
      throw new Error(`fx-geometry: unknown argument "${flag}" (try --help)`);
    }
  }
  return options;
}

/**
 * `report.md`: one table per preview, plus a summary of the counts.
 *
 * @param {{ base: string, seconds: number, previews: { preview: string, label: string, url: string, samples: number, rows: any[] }[] }} run
 * @returns {string}
 */
function reportMarkdown(run) {
  const total = run.previews.reduce((sum, preview) => sum + preview.rows.length, 0);
  const byType = new Map();
  for (const preview of run.previews) {
    for (const row of preview.rows) byType.set(row.type, (byType.get(row.type) ?? 0) + 1);
  }
  const lines = [
    "# /dev/units geometry audit",
    "",
    `Generated ${new Date().toISOString()} against \`${run.base}\` in ${(run.seconds / 60).toFixed(1)} min.`,
    "",
    `**${total} finding groups** across ${run.previews.length} previews ` +
      [...byType.entries()].map(([type, count]) => `${count} ${type}`).join(", "),
    "",
    "Thresholds: a shot is off-hull when its start point is more than " +
      `${SHOT_TOLERANCE_PX} px outside the firing side's hull box; a part is off-centre when it is more than ` +
      `${CENTRE_TOLERANCE * 100} % of the sprite size from the sprite centre; a glow is stray when it is ` +
      `visible on more than ${PERSISTENT_SHARE * 100} % of the frames and its centre is outside every ship box.`,
    "",
    "| preview | off-hull shot | off-centre part | hard edge | stray glow |",
    "| --- | --- | --- | --- | --- |",
  ];
  for (const preview of run.previews) {
    const count = (type) => preview.rows.filter((row) => row.type === type).length;
    lines.push(
      `| [${preview.preview}](#${preview.preview.replace(/[^a-z0-9-]/gi, "-").toLowerCase()}) | ${count("off-hull shot")} | ${count("off-centre part")} | ${count("hard edge")} | ${count("stray glow")} |`,
    );
  }
  lines.push("");
  for (const preview of run.previews) {
    lines.push(`## ${preview.preview}`, "");
    lines.push(`\`${preview.url}\` - ${preview.samples} samples. ${preview.label}`, "");
    if (preview.rows.length === 0) {
      lines.push("No findings.", "");
      continue;
    }
    lines.push("| first ms | last ms | unit | element | problem | numbers |");
    lines.push("| --- | --- | --- | --- | --- | --- |");
    for (const row of preview.rows) {
      const numbers = Object.entries(row.numbers)
        .map(([key, value]) => `${key} ${value}`)
        .join(", ");
      lines.push(
        `| ${row.firstMs}${row.lastMs === row.firstMs ? "" : `-${row.lastMs}`} | ${row.count}x | ${row.unit}${row.side ? ` (${row.side})` : ""} | \`${row.element}\` | ${row.type}: ${row.detail} | ${numbers} |`,
      );
    }
    lines.push("");
  }
  return lines.join("\n");
}

/** The tool's one entry point; importing this module (the vitest guard) never runs it. */
async function main() {
  const options = parseArgs(process.argv.slice(2));
  const views = readUnitViews();
  const planned = sheetPlan(views)
    .filter((sheet) => !options.only || sheet.view.id === options.only)
    .filter((sheet) => !options.version || sheet.version === options.version)
    .filter((sheet) => !options.mode || sheet.mode === options.mode);
  if (planned.length === 0) throw new Error("fx-geometry: nothing matches the filters (try --help)");

  const probe = await fetch(`${options.base.replace(/\/+$/, "")}/dev/units`).catch((error) => {
    throw new Error(`fx-geometry: cannot reach ${options.base} (${String(error)}). Start the two servers first - see --help.`);
  });
  if (!probe.ok) throw new Error(`fx-geometry: ${options.base}/dev/units answered HTTP ${probe.status}`);

  const outDir = options.out;
  await mkdir(outDir, { recursive: true });
  const { chromium } = await import("@playwright/test");
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 1 });
  const started = Date.now();
  /** @type {any[]} */
  const rawSamples = [];
  const previews = [];
  try {
    for (const sheet of planned) {
      const url = sheetUrl(options.base, sheet);
      const previewStarted = Date.now();
      await page.goto(url, { waitUntil: "load", timeout: 60_000 });
      await page.waitForSelector("[data-frozen]", { timeout: 30_000 });
      const rows = await page.evaluate(() => {
        return [...document.querySelectorAll("[data-kind]")]
          .filter((row) => row.querySelector("[data-formation]"))
          .map((row) => Boolean(row.querySelector('[data-base="ws"]')));
      });
      const maxMs =
        sheet.mode === "salvo" ? SALVO_MS : rows.some(Boolean) ? WAR_SUN_ENTRY_MS : ENTRY_MS;
      const state = { seenBolts: new Set() };
      const findings = [];
      const presence = new Map();
      let samples = 0;
      const origin = Date.now();
      for (let target = 0; target <= maxMs; target += SAMPLE_MS) {
        const wait = target - (Date.now() - origin);
        if (wait > 0) await page.waitForTimeout(wait);
        const ms = Date.now() - origin;
        const scene = await page.evaluate(sampleScene);
        samples += 1;
        rawSamples.push({ preview: sheet.slug, ms, scene });
        findings.push(...judgeSample(scene, ms, state));
        for (const part of scene.parts) {
          const record = presence.get(part.key) ?? { part, visible: 0, outside: 0, samples: 0 };
          record.samples += 1;
          if (part.opacity > OPACITY_FLOOR) record.visible += 1;
          const centre = centreOf(part.box);
          const inside = scene.ships.some((ship) => distanceToBox(centre, ship.hull) === 0);
          if (!inside) record.outside += 1;
          presence.set(part.key, record);
        }
      }
      for (const record of presence.values()) {
        if (record.samples === 0) continue;
        if (record.visible / record.samples > PERSISTENT_SHARE && record.outside === record.visible) {
          findings.push({
            type: "stray glow",
            ms: 0,
            unit: record.part.ship,
            side: "",
            element: record.part.cls,
            detail: `visible on ${Math.round((record.visible / record.samples) * 100)} % of the frames, centre outside every ship box`,
            numbers: { share: Math.round((record.visible / record.samples) * 100) },
          });
        }
      }
      previews.push({
        preview: sheet.slug,
        label: sheet.view.label,
        url,
        samples,
        rows: groupFindings(sheet.slug, findings),
      });
      const seconds = ((Date.now() - previewStarted) / 1000).toFixed(1);
      console.log(
        `[fx-geometry] ${previews.length}/${planned.length} ${sheet.slug} (${samples} samples, ${previews[previews.length - 1].rows.length} groups, ${seconds}s)`,
      );
    }
  } finally {
    await browser.close();
  }

  const seconds = (Date.now() - started) / 1000;
  const report = { generatedAt: new Date().toISOString(), base: options.base, seconds, previews };
  await writeFile(join(outDir, "report.md"), reportMarkdown({ ...report, previews }), "utf8");
  await writeFile(join(outDir, "report.json"), JSON.stringify(report, null, 1), "utf8");
  if (options.raw) await writeFile(options.raw, JSON.stringify(rawSamples), "utf8");
  const total = previews.reduce((sum, preview) => sum + preview.rows.length, 0);
  console.log(`[fx-geometry] ${total} finding groups in ${(seconds / 60).toFixed(1)} min -> ${join(outDir, "report.md")}`);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((error) => {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  });
}
