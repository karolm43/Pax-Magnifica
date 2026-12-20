/*
 * Where the unit description card goes when a ship is hovered in the battle window.
 *
 * One fixed place, never following the hovered ship (T-0785: the card jumped from ship to
 * ship). First choice is the free space under the centre column (`slot`): centred under the
 * dice and buttons, so it covers neither them nor any ship. The slot never shrinks the card
 * (a transform would take its 12 px text below the floor). When the full card does not fit
 * there - e.g. a tall centre column during hit assignment - it goes beside the whole fleet
 * panel - outer side, inner side, below, above - top-aligned to the panel, and only there
 * shrinks when no side has room (the previous behaviour).
 */

export type Box = { left: number; top: number; right: number; bottom: number };
export type Size = { width: number; height: number };
export type HoverPlacement = { left: number; top: number; scale: number };

/** Smallest scale the card is shrunk to; below this it would not be readable. */
export const MIN_HOVER_SCALE = 0.5;

const clamp = (value: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, value));

/**
 * @param slot    free space under the centre column (its width, from its bottom to the field's)
 * @param avoid   the hovered fleet's panel the card must not overlap
 * @param side    which side of the field the fleet is on ("left" = outer side is the left)
 */
export function placeHoverCard({
  slot,
  avoid,
  viewport,
  card,
  side,
}: {
  slot?: Box;
  avoid: Box;
  viewport: Size;
  card: Size;
  side: "left" | "right";
}): HoverPlacement {
  const margin = 12;
  const gap = 12;
  const fit = (width: number, height: number) =>
    width <= 0 || height <= 0 ? 0 : Math.min(1, width / card.width, height / card.height);

  if (slot && fit(slot.right - slot.left, slot.bottom - slot.top - gap) >= 1) {
    return { left: (slot.left + slot.right) / 2 - card.width / 2, top: slot.top + gap, scale: 1 };
  }

  const fullHeight = viewport.height - 2 * margin;
  const fullWidth = viewport.width - 2 * margin;
  const leftSpace = avoid.left - gap - margin;
  const rightSpace = viewport.width - margin - (avoid.right + gap);
  const aboveSpace = avoid.top - gap - margin;
  const belowSpace = viewport.height - margin - (avoid.bottom + gap);

  // Beside the panel: top-aligned to it, kept on screen.
  const besideTop = (scale: number) =>
    clamp(avoid.top, margin, viewport.height - margin - card.height * scale);
  // Above / below the panel: centred on it, kept on screen.
  const stackedLeft = (scale: number) =>
    clamp(
      (avoid.left + avoid.right) / 2 - (card.width * scale) / 2,
      margin,
      viewport.width - margin - card.width * scale,
    );

  const toLeft = {
    scale: fit(leftSpace, fullHeight),
    at: (s: number) => ({ left: avoid.left - gap - card.width * s, top: besideTop(s) }),
  };
  const toRight = {
    scale: fit(rightSpace, fullHeight),
    at: (s: number) => ({ left: avoid.right + gap, top: besideTop(s) }),
  };
  const below = {
    scale: fit(fullWidth, belowSpace),
    at: (s: number) => ({ left: stackedLeft(s), top: avoid.bottom + gap }),
  };
  const above = {
    scale: fit(fullWidth, aboveSpace),
    at: (s: number) => ({ left: stackedLeft(s), top: avoid.top - gap - card.height * s }),
  };
  // Outer side first (nothing of the battle there), then the inner side (centre column).
  const order = side === "left" ? [toLeft, toRight, below, above] : [toRight, toLeft, below, above];
  const full = order.find((c) => c.scale >= 1);
  const best = full ?? order.reduce((a, b) => (b.scale > a.scale ? b : a));
  const scale = Math.max(MIN_HOVER_SCALE, Math.min(1, best.scale));
  return { ...best.at(scale), scale };
}
