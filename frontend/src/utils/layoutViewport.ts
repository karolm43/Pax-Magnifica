/**
 * Layout viewport helpers for the UI-scale zoom (T-0703).
 *
 * The whole UI is scaled by CSS `zoom` on `<html>` (see `state/uiScale.ts`).
 * Chromium (measured in the T-0703 spike, 2560x1440 at zoom 1.3333 and
 * 1366x768 at 0.85) splits every length into two spaces:
 *
 * - **Layout px** (authored CSS px, unzoomed): `offsetWidth/Left/...`,
 *   element `clientWidth/Height`, `scrollWidth/Left/...`, computed-style
 *   lengths, `PointerEvent.offsetX/Y`, and anything assigned to
 *   `style.left/top/width/...` or a CSS transform. A 200px box at left:100px
 *   reports `offsetLeft=100`, `offsetWidth=200` under any zoom.
 * - **Client px** (physical screen px, layout x zoom): `getBoundingClientRect()`,
 *   `MouseEvent/PointerEvent.clientX/Y`, the arguments of
 *   `document.elementFromPoint(x, y)`, `window.innerWidth/innerHeight`,
 *   `visualViewport.width/height` (its `scale` stays 1 under CSS zoom, so
 *   `utils/zoom.ts` `getBrowserZoomScale()` is unaffected), and
 *   `documentElement.clientWidth/Height` — while `documentElement.offsetWidth`
 *   is the layout width (`innerWidth / zoom`).
 *
 * Consequences used across the app:
 * - Two client-space values compared with each other (rect vs rect,
 *   clientX vs `elementFromPoint`) are already consistent; never convert them.
 * - A client-space value written into a layout-space slot (style, transform,
 *   scroll position, a CSS variable consumed as px) must be divided by the
 *   UI scale first — `clientToLayoutPx` below. Verified in the spike:
 *   `style.left = 300/zoom` lands the element at physical x=300.
 * - The layout viewport size is `innerWidth / zoom` by `innerHeight / zoom`.
 * - Dice canvases (`dicePainter.ts`): pose/size inputs are layout px, so the
 *   painter multiplies by `devicePixelRatio x uiScale`; the backing store is
 *   then `layoutSize x dpr x uiScale = physicalSize x dpr`, sharp at any scale,
 *   and the canvas CSS size is the layout size.
 *
 * `getUiScale()` reads the `--ui-scale` custom property that `useUiScale`
 * sets on `<html>`; it falls back to the computed `zoom`. 1 when neither is set.
 */

/** Dispatched on `window` whenever the effective UI scale changes (zoom or slider). */
export const UI_SCALE_EVENT = "ti4-ui-scale";

/** The UI scale currently applied to `<html>` (1 when none has been applied). */
export function getUiScale(): number {
  if (typeof document === "undefined") return 1;
  const root = document.documentElement;
  const raw = root.style.getPropertyValue("--ui-scale");
  const parsed = Number.parseFloat(raw);
  if (Number.isFinite(parsed) && parsed > 0) return parsed;
  // The stylesheet default is 1; before the hook runs there is no inline zoom.
  const zoom = Number.parseFloat(getComputedStyle(root).zoom ?? "");
  return Number.isFinite(zoom) && zoom > 0 ? zoom : 1;
}

/** Client (physical) px -> layout px. Pass `scale` only in tests. */
export function clientToLayoutPx(value: number, scale: number = getUiScale()): number {
  return scale > 0 ? value / scale : value;
}

/** Layout px -> client (physical) px. Pass `scale` only in tests. */
export function layoutToClientPx(value: number, scale: number = getUiScale()): number {
  return value * scale;
}

/** Viewport size in layout px: what `100vw`/`100vh` should measure after the zoom. */
export function layoutViewportSize(
  scale: number = getUiScale(),
  win: { innerWidth: number; innerHeight: number } = window,
): { width: number; height: number } {
  return {
    width: clientToLayoutPx(win.innerWidth, scale),
    height: clientToLayoutPx(win.innerHeight, scale),
  };
}

/** A client-space point (`clientX/Y`, a click point) as layout px. */
export function clientPointToLayoutPoint(
  point: { x: number; y: number },
  scale: number = getUiScale(),
): { x: number; y: number } {
  return { x: clientToLayoutPx(point.x, scale), y: clientToLayoutPx(point.y, scale) };
}

/** A layout-space point as client px (e.g. for `elementFromPoint`). */
export function layoutPointToClientPoint(
  point: { x: number; y: number },
  scale: number = getUiScale(),
): { x: number; y: number } {
  return { x: layoutToClientPx(point.x, scale), y: layoutToClientPx(point.y, scale) };
}

export type LayoutRect = {
  left: number;
  top: number;
  right: number;
  bottom: number;
  width: number;
  height: number;
  x: number;
  y: number;
};

/** A `getBoundingClientRect()` (client px) as layout px. */
export function clientRectToLayoutRect(
  rect: Pick<DOMRect, "left" | "top" | "right" | "bottom" | "width" | "height" | "x" | "y">,
  scale: number = getUiScale(),
): LayoutRect {
  return {
    left: clientToLayoutPx(rect.left, scale),
    top: clientToLayoutPx(rect.top, scale),
    right: clientToLayoutPx(rect.right, scale),
    bottom: clientToLayoutPx(rect.bottom, scale),
    width: clientToLayoutPx(rect.width, scale),
    height: clientToLayoutPx(rect.height, scale),
    x: clientToLayoutPx(rect.x, scale),
    y: clientToLayoutPx(rect.y, scale),
  };
}

/** Tell scale listeners (HUD metrics, breakpoints) to re-read after a scale change. */
export function notifyUiScaleChanged(): void {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(UI_SCALE_EVENT));
}
