import { useEffect, useLayoutEffect, useState } from "react";
import {
  UI_SCALE_EVENT,
  getUiScale,
  layoutViewportSize,
  notifyUiScaleChanged,
} from "@/utils/layoutViewport";
import { isMobileDevice } from "@/utils/isTouchDevice";

/**
 * Automatic UI scale (T-0703, gentler above 1080p in T-0706, user decision
 * 2026-12-18): at or below 1920x1080 the interface tracks the window size
 * toward the 0.85 floor as before; above 1080p the scale grows at only
 * a quarter of the size ratio, so 2560x1440 opens near the size the user
 * chose by hand (~108%) instead of 133%, and 3840x2160 (4K) is 125%:
 *
 *   r         = min(innerWidth / 1920, innerHeight / 1080)
 *   auto      = r <= 1 ? max(r, 0.85) : min(1 + 0.25 x (r - 1), 2.0)
 *   effective = auto x slider        (slider 0.75-1.50, default 1.00)
 *
 * In a small window the slider ends earlier (plan decision 69, 2026-12-23, `uiScaleFor`): the layout viewport
 * stays at least 1280x720 for every value above 100%. The stored choice is kept for a bigger window.
 *
 * Applied as CSS `zoom` on `<html>` plus the `--ui-scale` custom property the
 * CSS viewport tokens (`--vh-ui`/`--vw-ui` in `themeSharedTokens.css`) divide
 * by. `window.innerWidth/innerHeight` do not change under CSS zoom, so the
 * automatic scale has no feedback loop. The map keeps its own zoom ladder;
 * this scale multiplies the whole UI, board included, exactly like browser zoom.
 *
 * Layout breakpoints follow the scaled layout width (T-0714)
 * ------------------------------------------------------------
 * CSS `@media (min-width/max-width/min-height/max-height)` compares the raw
 * window (client px), so it ignored `zoom` on `<html>`. Every width/height
 * media query in the stylesheets under `frontend/src` is therefore replaced by
 * an attribute selector on `<html>` driven by the *layout* viewport size
 * (`innerWidth/innerHeight / scale`, see `utils/layoutViewport.ts`), so a
 * compact or wide layout switches at the same layout width/height at every
 * UI scale (and at 1920x1080 / 100% the breakpoints are byte-identical).
 * `styles/noWindowMediaQueries.test.ts` guards that no window-dimension
 * `@media` comes back. Container queries already measure layout px and are
 * left alone.
 *
 * This module writes boolean attributes on `<html>` for every threshold T in
 * layout px (em media thresholds: 1em = 16 layout px):
 *
 *   data-lw-max-<key>  width  <= T     data-lw-min-<key>  width  >= T
 *   data-lw-lt-<key>   width  <  T     data-lw-gt-<key>   width  >  T
 *   data-lh-max-<key>  height <= T     data-lh-min-<key>  height >= T
 *   data-lh-lt-<key>   height <  T     data-lh-gt-<key>   height >  T
 *
 * `<key>` is T with `.` written as `_` (767.9 -> `767_9`), preserving the old
 * inclusive/exclusive media-query bounds exactly. CSS adds zero specificity:
 * modules use `:where(:global(html[data-lw-max-1400])) .class` and plain CSS
 * uses `:where(html[...]) .class` / `:root:where([data-lw-min-768])`, so the
 * cascade order is unchanged.
 *
 * Bucket list in layout px:
 *   width:  500 560 576 640 660 700 720 767.84 767.9 768 800 820 840 860
 *           900 960 980 991.84 1000 1024 1100 1101 1180 1199 1200 1280
 *           1366 1400 1440 1500 1600 1680 1750
 *   height: 660 800 820 850 860 900 920 940 1200 1250
 *
 * They are recomputed by `applyUiScale` (every scale change), by the resize
 * listener in `useUiScale`, and once before React mounts in `main.tsx`, so
 * the first paint already has the right attributes.
 */
export const UI_SCALE_AUTO_MIN = 0.85;
export const UI_SCALE_AUTO_MAX = 2.0;
/** Growth slope above the 1080p reference: auto grows 0.25 per unit of size ratio above 1 (T-0706). */
export const UI_SCALE_ABOVE_REFERENCE_SLOPE = 0.25;
export const UI_SCALE_SLIDER_MIN = 0.75;
export const UI_SCALE_SLIDER_MAX = 1.5;
export const UI_SCALE_SLIDER_STEP = 0.05;
export const UI_SCALE_SLIDER_DEFAULT = 1.0;
const REFERENCE_WIDTH = 1920;
const REFERENCE_HEIGHT = 1080;
/** The smallest layout viewport (layout px) a slider value above 100% may leave. */
const MIN_LAYOUT_WIDTH = 1280;
const MIN_LAYOUT_HEIGHT = 720;

/** Layout-width thresholds (layout px) mirrored as `data-lw-*` attributes on `<html>`. */
export const LAYOUT_WIDTH_THRESHOLDS = [
  500, 560, 576, 640, 660, 700, 720, 767.84, 767.9, 768, 800, 820, 840, 860, 900,
  960, 980, 991.84, 1000, 1024, 1100, 1101, 1180, 1199, 1200, 1280, 1366, 1400,
  1440, 1500, 1600, 1680, 1750,
] as const;

/** Layout-height thresholds (layout px) mirrored as `data-lh-*` attributes on `<html>`. */
export const LAYOUT_HEIGHT_THRESHOLDS = [
  660, 800, 820, 850, 860, 900, 920, 940, 1200, 1250,
] as const;

/** Attribute-key form of a layout threshold: `1400` -> `1400`, `767.9` -> `767_9`. */
export function layoutThresholdKey(threshold: number): string {
  const text = Number.isInteger(threshold)
    ? String(threshold)
    : threshold.toFixed(4).replace(/0+$/, "");
  return text.replace(".", "_");
}

/** The automatic factor for a window of `width` x `height` (real, unzoomed px). */
export function computeAutoScale(width: number, height: number): number {
  if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0) return 1;
  const raw = Math.min(width / REFERENCE_WIDTH, height / REFERENCE_HEIGHT);
  if (raw <= 1) return Math.max(UI_SCALE_AUTO_MIN, raw);
  return Math.min(UI_SCALE_AUTO_MAX, 1 + UI_SCALE_ABOVE_REFERENCE_SLOPE * (raw - 1));
}

/** A slider value: snapped to 0.05 steps and clamped to 75-150%; anything else -> 100%. */
export function clampUiScaleSlider(value: unknown): number {
  if (typeof value !== "number" || !Number.isFinite(value)) return UI_SCALE_SLIDER_DEFAULT;
  const snapped = Math.round(value / UI_SCALE_SLIDER_STEP) * UI_SCALE_SLIDER_STEP;
  const clamped = Math.min(UI_SCALE_SLIDER_MAX, Math.max(UI_SCALE_SLIDER_MIN, snapped));
  return Number(clamped.toFixed(2));
}

/** Stored-settings resolver: old saved settings without the key load as 100%. */
export function resolveUiScaleSlider(value: unknown): number {
  return clampUiScaleSlider(value);
}

export type WindowSize = { width: number; height: number };

/**
 * The UI scale in force for a stored slider value in this window (real, unzoomed px): the automatic
 * factor, the highest slider step the window has room for (100-150%), the slider value in force and
 * the effective scale. The phone layout has the whole range.
 */
export function uiScaleFor(stored: number, { width, height }: WindowSize, phone = isMobileDevice()) {
  const auto = computeAutoScale(width, height);
  const room = Math.min(width / MIN_LAYOUT_WIDTH, height / MIN_LAYOUT_HEIGHT) / auto;
  // The small allowance keeps a step that fits exactly from being lost to rounding.
  const step = Math.floor(room / UI_SCALE_SLIDER_STEP + 1e-6) * UI_SCALE_SLIDER_STEP;
  const max = phone ? UI_SCALE_SLIDER_MAX : clampUiScaleSlider(Math.max(UI_SCALE_SLIDER_DEFAULT, step));
  const slider = Math.min(clampUiScaleSlider(stored), max);
  return { auto, max, slider, effective: effectiveScale(auto, slider) };
}

/** Effective scale = automatic factor x the Settings slider. */
export function effectiveScale(auto: number, slider: number): number {
  return auto * clampUiScaleSlider(slider);
}

/**
 * Names of the layout breakpoint attributes active for a layout viewport of
 * `width` x `height` layout px (pure, for tests).
 */
export function layoutBreakpointAttributeNames(width: number, height: number): string[] {
  if (!Number.isFinite(width) || !Number.isFinite(height)) return [];
  const names: string[] = [];
  const append = (axis: "lw" | "lh", threshold: number, size: number) => {
    const key = layoutThresholdKey(threshold);
    if (size <= threshold) names.push(`data-${axis}-max-${key}`);
    if (size >= threshold) names.push(`data-${axis}-min-${key}`);
    if (size < threshold) names.push(`data-${axis}-lt-${key}`);
    if (size > threshold) names.push(`data-${axis}-gt-${key}`);
  };
  for (const threshold of LAYOUT_WIDTH_THRESHOLDS) append("lw", threshold, width);
  for (const threshold of LAYOUT_HEIGHT_THRESHOLDS) append("lh", threshold, height);
  return names;
}

/**
 * Recompute the layout breakpoint attributes on `<html>` from the current
 * layout viewport (`innerWidth/innerHeight / scale`). `scale` defaults to the
 * `--ui-scale` token on `<html>`. Stale `data-lw-*` / `data-lh-*` attributes
 * are derived from the live DOM (survives HMR resets).
 */
export function syncLayoutBreakpoints(scale: number = getUiScale()): void {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  const { width, height } = layoutViewportSize(scale);
  const next = layoutBreakpointAttributeNames(width, height);
  const nextSet = new Set(next);
  for (const attr of Array.from(root.attributes)) {
    if (
      (attr.name.startsWith("data-lw-") || attr.name.startsWith("data-lh-")) &&
      !nextSet.has(attr.name)
    ) {
      root.removeAttribute(attr.name);
    }
  }
  for (const name of next) root.setAttribute(name, "");
}

/** Comparison applied to the layout viewport by `useLayoutBreakpoint`. */
export type LayoutBreakpointOp = "min" | "max" | "lt" | "gt";

/** Pure comparison shared by the CSS attribute buckets and `useLayoutBreakpoint`. */
export function matchesLayoutBreakpoint(
  size: number,
  op: LayoutBreakpointOp,
  threshold: number,
): boolean {
  switch (op) {
    case "max":
      return size <= threshold;
    case "min":
      return size >= threshold;
    case "lt":
      return size < threshold;
    case "gt":
      return size > threshold;
  }
}

function currentLayoutBreakpoint(
  op: LayoutBreakpointOp,
  threshold: number,
  axis: "width" | "height",
): boolean {
  if (typeof window === "undefined") return false;
  const { width, height } = layoutViewportSize(getUiScale());
  return matchesLayoutBreakpoint(axis === "width" ? width : height, op, threshold);
}

/**
 * React hook: does the current *layout* viewport width (or height) satisfy
 * `op threshold`, e.g. `useLayoutBreakpoint("max", 720)` mirrors the CSS
 * `html[data-lw-max-720]` attribute. Re-evaluates on window resize and
 * `UI_SCALE_EVENT`, so JS and CSS switch together at every UI scale (T-0714).
 */
export function useLayoutBreakpoint(
  op: LayoutBreakpointOp,
  threshold: number,
  axis: "width" | "height" = "width",
): boolean {
  const [matches, setMatches] = useState(() => currentLayoutBreakpoint(op, threshold, axis));
  useEffect(() => {
    const update = () => setMatches(currentLayoutBreakpoint(op, threshold, axis));
    update();
    window.addEventListener("resize", update);
    window.addEventListener(UI_SCALE_EVENT, update);
    return () => {
      window.removeEventListener("resize", update);
      window.removeEventListener(UI_SCALE_EVENT, update);
    };
  }, [op, threshold, axis]);
  return matches;
}

/** Write the effective scale onto `<html>`: the `zoom`, the `--ui-scale` token and the layout breakpoint attributes. */
export function applyUiScale(effective: number): void {
  const root = document.documentElement;
  root.style.zoom = `${effective}`;
  root.style.setProperty("--ui-scale", `${effective}`);
  syncLayoutBreakpoints(effective);
  notifyUiScaleChanged();
}

/** The window in real (unzoomed) px, which is what `uiScaleFor` takes. */
export function windowSize(): WindowSize {
  return { width: window.innerWidth, height: window.innerHeight };
}

/** `windowSize` that follows every resize. */
export function useWindowSize(): WindowSize {
  const [size, setSize] = useState(windowSize);
  useEffect(() => {
    const onResize = () => setSize(windowSize());
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);
  return size;
}

/**
 * Mount once at the app root (router root in `main.tsx`, so the main menu,
 * lobby and game all scale). `slider` is the Settings "UI scale" value;
 * the hook recomputes the scale in force on every window resize and applies
 * it. Takes the slider as a parameter so this module stays free of
 * the settings store (which imports `resolveUiScaleSlider` from here).
 */
export function useUiScale(slider: number): number {
  const { effective } = uiScaleFor(slider, useWindowSize());

  // Resizing inside the scale floor/cap keeps `effective` unchanged, so the
  // layout breakpoint attributes still have to follow the new window size.
  useEffect(() => {
    const onResize = () => syncLayoutBreakpoints(effective);
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [effective]);
  // Layout effect (T-0703 review): the zoom lands before the first paint, so
  // the app never flashes at scale 1 on load/resize.
  useLayoutEffect(() => {
    applyUiScale(effective);
  }, [effective]);

  return effective;
}
