import { useEffect, useLayoutEffect, useState } from "react";
import { notifyUiScaleChanged } from "@/utils/layoutViewport";

/**
 * Automatic UI scale (T-0703, user decision 2026-12-18): the interface is drawn
 * as if the window were 1920x1080, whatever its real size:
 *
 *   auto      = clamp(min(innerWidth / 1920, innerHeight / 1080), 0.85, 2.0)
 *   effective = auto x slider        (slider 0.75-1.50, default 1.00)
 *
 * Applied as CSS `zoom` on `<html>` plus the `--ui-scale` custom property the
 * CSS viewport tokens (`--vh-ui`/`--vw-ui` in `themeSharedTokens.css`) divide
 * by. `window.innerWidth/innerHeight` do not change under CSS zoom, so the
 * automatic scale has no feedback loop. The map keeps its own zoom ladder;
 * this scale multiplies the whole UI, board included, exactly like browser zoom.
 */
export const UI_SCALE_AUTO_MIN = 0.85;
export const UI_SCALE_AUTO_MAX = 2.0;
export const UI_SCALE_SLIDER_MIN = 0.75;
export const UI_SCALE_SLIDER_MAX = 1.5;
export const UI_SCALE_SLIDER_STEP = 0.05;
export const UI_SCALE_SLIDER_DEFAULT = 1.0;
const REFERENCE_WIDTH = 1920;
const REFERENCE_HEIGHT = 1080;

/** The automatic factor for a window of `width` x `height` (real, unzoomed px). */
export function computeAutoScale(width: number, height: number): number {
  if (!Number.isFinite(width) || !Number.isFinite(height) || width <= 0 || height <= 0) return 1;
  const raw = Math.min(width / REFERENCE_WIDTH, height / REFERENCE_HEIGHT);
  return Math.min(UI_SCALE_AUTO_MAX, Math.max(UI_SCALE_AUTO_MIN, raw));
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

/** Effective scale = automatic factor x the Settings slider. */
export function effectiveScale(auto: number, slider: number): number {
  return auto * clampUiScaleSlider(slider);
}

/** Write the effective scale onto `<html>`: the `zoom` and the `--ui-scale` token. */
export function applyUiScale(effective: number): void {
  const root = document.documentElement;
  root.style.zoom = `${effective}`;
  root.style.setProperty("--ui-scale", `${effective}`);
  notifyUiScaleChanged();
}

function windowAutoScale(): number {
  return computeAutoScale(window.innerWidth, window.innerHeight);
}

/**
 * Mount once at the app root (router root in `main.tsx`, so the main menu,
 * lobby and game all scale). `slider` is the Settings "UI scale" value;
 * the hook recomputes the automatic factor on every window resize and applies
 * the product. Takes the slider as a parameter so this module stays free of
 * the settings store (which imports `resolveUiScaleSlider` from here).
 */
export function useUiScale(slider: number): number {
  const [auto, setAuto] = useState(windowAutoScale);

  useEffect(() => {
    const onResize = () => setAuto(windowAutoScale());
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  const effective = effectiveScale(auto, slider);
  // Layout effect (T-0703 review): the zoom lands before the first paint, so
  // the app never flashes at scale 1 on load/resize.
  useLayoutEffect(() => {
    applyUiScale(effective);
  }, [effective]);

  return effective;
}
