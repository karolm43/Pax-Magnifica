/*
 * Where the unit description card goes when a ship is hovered in the battle window.
 *
 * The card must never cover the hovered fleet (its ships are what the player clicks): it is
 * placed in free space BESIDE the whole fleet panel - outer side, inner side (towards the centre
 * column), below, above - and shrinks when no side has room for it at full size.
 */

export type Box = { left: number; top: number; right: number; bottom: number };
export type Size = { width: number; height: number };
export type HoverPlacement = { left: number; top: number; scale: number };

/** Smallest scale the card is shrunk to; below this it would not be readable. */
export const MIN_HOVER_SCALE = 0.5;

const clamp = (value: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, value));

/**
 * @param anchor  the hovered ship (the card is centred on it along the free side)
 * @param avoid   the fleet panel the card must not overlap
 * @param side    which side of the field the fleet is on ("left" = outer side is the left)
 */
export function placeHoverCard({
  anchor,
  avoid,
  viewport,
  card,
  side,
  margin = 12,
  gap = 12,
}: {
  anchor: Box;
  avoid: Box;
  viewport: Size;
  card: Size;
  side: "left" | "right";
  margin?: number;
  gap?: number;
}): HoverPlacement {
  const fullHeight = viewport.height - 2 * margin;
  const fullWidth = viewport.width - 2 * margin;
  const leftSpace = avoid.left - gap - margin;
  const rightSpace = viewport.width - margin - (avoid.right + gap);
  const aboveSpace = avoid.top - gap - margin;
  const belowSpace = viewport.height - margin - (avoid.bottom + gap);
  const fit = (width: number, height: number) =>
    width <= 0 || height <= 0 ? 0 : Math.min(1, width / card.width, height / card.height);

  // Vertical placement for a card beside the panel: centred on the ship, kept on screen.
  const besideTop = (scale: number) =>
    clamp(
      (anchor.top + anchor.bottom) / 2 - (card.height * scale) / 2,
      margin,
      viewport.height - margin - card.height * scale,
    );
  // Horizontal placement for a card above / below the panel.
  const stackedLeft = (scale: number) =>
    clamp(
      (anchor.left + anchor.right) / 2 - (card.width * scale) / 2,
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
