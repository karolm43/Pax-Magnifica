import {
  clientRectToLayoutRect,
  clientToLayoutPx,
  layoutViewportSize,
} from "@/utils/layoutViewport";

/**
 * A raw cursor delta (client px) as a layout-space delta, for drags whose
 * element box could not be read (no clamp available). Drag deltas - like the
 * persisted panel positions built from them - are layout px (T-0703).
 */
export function layoutDragDelta(dx: number, dy: number): { dx: number; dy: number } {
  return { dx: clientToLayoutPx(dx), dy: clientToLayoutPx(dy) };
}

/**
 * Clamps the drag of a window by its handle so the window stays WHOLE on screen
 * (every draggable window: floating ``Modal``, the strategy card table;
 * ``useDraggablePanel`` has its own clamping). ``rect`` is the window's rect when
 * grabbed, ``dx/dy`` the cursor movement since that moment. A window bigger than
 * the screen can only move so far that one of its edges stays visible.
 *
 * ``rect`` and ``dx/dy`` come in client px (rect / cursor movement); the returned
 * delta is in layout px, ready to add to a layout-space offset (T-0703, see
 * `layoutViewport.ts`).
 */
export function clampDragDelta(
  rect: { left: number; top: number; right: number; bottom: number },
  dx: number,
  dy: number,
  margin = 4,
): { dx: number; dy: number } {
  // DOMRect's fields are prototype getters: an object spread (`{ ...rect }`) copies none of
  // them in a real browser, so read the edges explicitly (T-0741).
  const layoutRect = clientRectToLayoutRect({
    left: rect.left,
    top: rect.top,
    right: rect.right,
    bottom: rect.bottom,
    width: rect.right - rect.left,
    height: rect.bottom - rect.top,
    x: rect.left,
    y: rect.top,
  });
  const viewport = layoutViewportSize();
  const range = (low: number, high: number, v: number) =>
    Math.min(Math.max(v, Math.min(low, high)), Math.max(low, high));
  return {
    dx: range(margin - layoutRect.left, viewport.width - margin - layoutRect.right, clientToLayoutPx(dx)),
    dy: range(margin - layoutRect.top, viewport.height - margin - layoutRect.bottom, clientToLayoutPx(dy)),
  };
}
