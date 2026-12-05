/**
 * Where the tutorial callout goes (pure). It is laid beside what it talks about and looks for
 * a spot that covers neither the targets nor anything the player needs to read or press. Every
 * spot on a coarse grid gets a price; the cheapest one wins.
 */
export type Box = { top: number; left: number; width: number; height: number };
export type Size = { width: number; height: number };

/** Padding of a ring around its target, and the gap between the ring and the callout (px). */
export const RING_PAD = 6;
export const GAP = 18;
/** Minimum distance from the viewport edge (px). */
export const MARGIN = 12;
/** Distance between two spots that are tried (px). */
const GRID = 16;
/** A target larger than this share of the screen cannot be walked around (the board). */
const HUGE_SHARE = 0.45;
/** A target this small in both directions gets the callout right next to it. */
const FAR = 220;

export type Surroundings = {
  /** Never covered: a window that asks something, its buttons, the hand. */
  keep: Box[];
  /** Covered only when there is no better place: the other panels. */
  avoid: Box[];
};

export type Placement = {
  top: number;
  left: number;
  /** It covers no target and nothing the player needs. */
  clear: boolean;
  /** From the callout to the ring it talks about; null when the target lies all around it. */
  pointer: { x1: number; y1: number; x2: number; y2: number } | null;
};

const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(v, Math.max(lo, hi)));

/** The target's rect padded by the ring and clipped to the viewport; null when fully off-screen. */
export function ringBox(rect: Box, viewport: Size): Box | null {
  const left = Math.max(0, rect.left - RING_PAD);
  const top = Math.max(0, rect.top - RING_PAD);
  const right = Math.min(viewport.width, rect.left + rect.width + RING_PAD);
  const bottom = Math.min(viewport.height, rect.top + rect.height + RING_PAD);
  if (right <= left || bottom <= top) return null;
  return { top, left, width: right - left, height: bottom - top };
}

/** Shared area of two boxes (px²). */
export function overlap(a: Box, b: Box): number {
  const w = Math.min(a.left + a.width, b.left + b.width) - Math.max(a.left, b.left);
  const h = Math.min(a.top + a.height, b.top + b.height) - Math.max(a.top, b.top);
  return w > 0 && h > 0 ? w * h : 0;
}

/** Boxes that touch each other (a fan of cards) become the one box around them. */
export function joinTouching(boxes: Box[]): (Box & { joined: boolean })[] {
  const groups: (Box & { joined: boolean })[] = [];
  for (const box of boxes) {
    let group = { ...box, joined: false };
    for (let i = groups.length - 1; i >= 0; i--) {
      if (distance(group, groups[i]) > RING_PAD) continue;
      const [other] = groups.splice(i, 1);
      const left = Math.min(group.left, other.left);
      const top = Math.min(group.top, other.top);
      group = {
        left,
        top,
        width: Math.max(group.left + group.width, other.left + other.width) - left,
        height: Math.max(group.top + group.height, other.top + other.height) - top,
        joined: true,
      };
    }
    groups.push(group);
  }
  return groups;
}

/** Empty distance between two boxes; 0 when they touch. */
function distance(a: Box, b: Box): number {
  const dx = Math.max(b.left - (a.left + a.width), a.left - (b.left + b.width), 0);
  const dy = Math.max(b.top - (a.top + a.height), a.top - (b.top + b.height), 0);
  return Math.hypot(dx, dy);
}

export const isHuge = (box: Box, viewport: Size) =>
  box.width * box.height > viewport.width * viewport.height * HUGE_SHARE;

/**
 * A box entirely outside another one: a target its own scroll container has pushed out of sight.
 * A partly visible target still gets its ring - it can be seen and clicked.
 */
export function outside(a: Box, b: Box): boolean {
  return (
    a.left + a.width <= b.left ||
    a.left >= b.left + b.width ||
    a.top + a.height <= b.top ||
    a.top >= b.top + b.height
  );
}

/** How far the two boxes are out of line with each other: 0 when the callout sits centred. */
function offAxis(a: Box, b: Box): number {
  const dx = Math.abs(a.left + a.width / 2 - b.left - b.width / 2);
  const dy = Math.abs(a.top + a.height / 2 - b.top - b.height / 2);
  return Math.min(dx, dy);
}

function pointerBetween(callout: Box, ring: Box): Placement["pointer"] {
  const x2 = clamp(callout.left + callout.width / 2, ring.left, ring.left + ring.width);
  const y2 = clamp(callout.top + callout.height / 2, ring.top, ring.top + ring.height);
  const x1 = clamp(x2, callout.left + 14, callout.left + callout.width - 14);
  const y1 = clamp(y2, callout.top + 14, callout.top + callout.height - 14);
  // From the edge of the callout, not from inside it.
  const dx = x2 < callout.left ? -1 : x2 > callout.left + callout.width ? 1 : 0;
  const dy = y2 < callout.top ? -1 : y2 > callout.top + callout.height ? 1 : 0;
  if (dx === 0 && dy === 0) return null;
  if (dy !== 0) return { x1, y1: dy < 0 ? callout.top : callout.top + callout.height, x2, y2 };
  return { x1: dx < 0 ? callout.left : callout.left + callout.width, y1, x2, y2 };
}

/**
 * The best spot for a callout of this size beside the first ring. `previous` keeps it where it
 * is while that spot is still free, so that it does not wander when the screen moves a little.
 */
export function placeCallout(
  rings: Box[],
  callout: Size,
  viewport: Size,
  { keep, avoid }: Surroundings = { keep: [], avoid: [] },
  previous?: { top: number; left: number } | null,
): Placement {
  const small = rings.filter((ring) => !isHuge(ring, viewport));
  const main = small[0] ?? null;
  const maxLeft = Math.max(MARGIN, viewport.width - callout.width - MARGIN);
  const maxTop = Math.max(MARGIN, viewport.height - callout.height - MARGIN);

  const boxAt = (left: number, top: number): Box => ({ left, top, ...callout });
  const covers = (box: Box) =>
    small.reduce((sum, ring) => sum + overlap(box, ring), 0) +
    keep.reduce((sum, other) => sum + overlap(box, other), 0);
  const price = (box: Box) => {
    let cost = covers(box) * 10 + avoid.reduce((sum, other) => sum + overlap(box, other), 0) * 0.05;
    if (main) {
      const away = distance(box, main);
      cost += Math.abs(away - GAP) * 4 + offAxis(box, main) * 0.5;
    } else {
      // The whole board is meant: low and in the middle, where the eye rests. A page full of things
      // to read keeps its middle free.
      const x = rings.length > 0 ? viewport.width : viewport.width / 2;
      cost += Math.abs(box.left + box.width / 2 - x) * 0.3;
      cost += Math.abs(box.top + box.height - viewport.height * 0.8) * 0.3;
    }
    return cost;
  };
  const result = (box: Box): Placement => ({
    top: box.top,
    left: box.left,
    clear: covers(box) === 0,
    pointer: main ? pointerBetween(box, main) : null,
  });

  if (previous) {
    const box = boxAt(clamp(previous.left, MARGIN, maxLeft), clamp(previous.top, MARGIN, maxTop));
    if (covers(box) === 0 && (!main || distance(box, main) <= FAR)) return result(box);
  }

  const lefts = new Set<number>([maxLeft]);
  const tops = new Set<number>([maxTop]);
  for (let x = MARGIN; x < maxLeft; x += GRID) lefts.add(x);
  for (let y = MARGIN; y < maxTop; y += GRID) tops.add(y);
  if (main) {
    const right = main.left + main.width;
    const bottom = main.top + main.height;
    for (const x of [
      main.left + main.width / 2 - callout.width / 2,
      main.left,
      right - callout.width,
      right + GAP,
      main.left - GAP - callout.width,
    ]) {
      lefts.add(clamp(x, MARGIN, maxLeft));
    }
    for (const y of [
      main.top + main.height / 2 - callout.height / 2,
      main.top,
      bottom - callout.height,
      bottom + GAP,
      main.top - GAP - callout.height,
    ]) {
      tops.add(clamp(y, MARGIN, maxTop));
    }
  }
  let best = boxAt(maxLeft, MARGIN);
  let lowest = Infinity;
  for (const left of lefts) {
    for (const top of tops) {
      const box = boxAt(left, top);
      const cost = price(box);
      if (cost < lowest) {
        lowest = cost;
        best = box;
      }
    }
  }
  return result(best);
}
