/**
 * Battle formation layout - pure arithmetic, no DOM. `planFormation` picks the largest ship scale
 * at which the whole fleet fits its panel: a few ships fill the stage, 30 units still fit. The
 * ratio between ship types (`SHIP_SIZE`) never changes, only the common scale does.
 */

/* Size of a unit on the battlefield by asyncId: capital ships clearly larger than escorts,
   fighters and infantry small - the scale conveys the "weight" of the unit. */
const SHIP_SIZE: Record<string, number> = {
  ws: 136,
  fs: 128,
  dn: 108,
  cv: 96,
  ca: 80,
  dd: 66,
  ff: 38,
  mf: 66,
  gf: 42,
  // PAX relic Tyrant's Lament (T-0179, user 2026-12-07 "a bit bigger in battle"): the biggest hull
  // after the war sun - above the flagship, below the war sun.
  tyrantslament: 134,
};

/**
 * Height of the hull on screen as a fraction of the slot. Ships lie on their side (the artwork is
 * turned by 45 degrees), so they are much longer than tall; figures and the war sun are not.
 */
const HULL_RATIO: Record<string, number> = {
  ws: 0.86,
  fs: 0.64,
  dn: 0.62,
  cv: 0.5,
  ca: 0.48,
  dd: 0.74,
  // PAX relic Tyrant's Lament (T-0179): a long dreadnought hull, a touch flatter than the flagship.
  tyrantslament: 0.6,
};

/* Battle line (0 = front, nearest to the enemy): fighters and destroyers in front, capital ships
   at the back; in ground combat infantry stands in front of mechs. */
const RANK: Record<string, number> = {
  ff: 0,
  gf: 0,
  dd: 1,
  mf: 1,
  ca: 2,
  cv: 3,
  dn: 4,
  fs: 5,
  ws: 5,
  // PAX relic Tyrant's Lament (T-0179): the back line with the flagship and the war sun - the
  // heaviest hulls stand furthest from the enemy.
  tyrantslament: 5,
};

/** Sprite height as a fraction of the slot (the rest is room for the drift and the glow). */
export const SPRITE_RATIO = 0.78;
/**
 * Ceiling of the scale, also for a single ship (T-0031): the fleets are small against the planet
 * and the stars. A small battle is filled with distance and movement, never with larger ships.
 */
const MAX_FIT = 1;
/** Depth: every line further back is a little smaller and darker. */
const DEPTH_STEP = 0.03;
const MIN_FIT = 0.2;
/** Share of the panel the formation may use (the rest: drift and glow). */
const FILL = 0.95;
/** The winning fleet steps forward by this much (`victorAdvance` in the CSS) and must not be cut. */
const VICTORY_STEP = 26;
const MAX_COLS = 4;
/** A table higher than the whole field still leaves the ships this much (px). */
const MIN_ROOM = 40;
/** Free space between a rank and the unit table (px). */
const TABLE_GAP = 12;
/** Below this scale the name plates would be wider than the ships - the unit table has the names. */
const LABEL_MIN_FIT = 0.75;
const LABEL_WIDTH = 118;
/** Height under the hull: hit point bar, plus the name plate (one or two lines). */
const FOOT = { none: 18, faction: 40, flagship: 56 };
const RANK_GAP = 14;
const COL_GAP = 12;
const ROW_GAP = 6;
/** The outer ships of a column stand back by this much per place (wedge towards the enemy). */
export const ARC = 22;

export type FormationShip = { id: string; asyncId: string };
type Placed = { ship: FormationShip };
export type RankLayout = "column" | "grid" | "wing";

export function shipSize(asyncId: string): number {
  return SHIP_SIZE[asyncId] ?? 64;
}

/** Hull height as a fraction of the slot (ground combat: standing figures). */
export function hullRatio(asyncId: string): number {
  return HULL_RATIO[asyncId] ?? 0.92;
}

/**
 * Groups units into ranks, front line first. `no` is the rank number from `RANK` - a STABLE key of
 * the container: an index or the first ship's type would change when a rank or a ship is gone, and
 * a new key remounts every ship of the rank and replays its animations.
 */
export function ranks<T extends Placed>(views: T[]): { no: number; list: T[] }[] {
  const byRank = new Map<number, T[]>();
  for (const view of views) {
    const rank = RANK[view.ship.asyncId] ?? 3;
    byRank.set(rank, [...(byRank.get(rank) ?? []), view]);
  }
  return [...byRank.entries()].sort((a, b) => a[0] - b[0]).map(([no, list]) => ({ no, list }));
}

/** Squadron size, and how the wingmen sit: steps back and sideways as a fraction of the slot. */
const SQUADRON = 5;
const WING_BACK = 0.95;
const WING_SIDE = 0.8;

/** Fighters split into squadrons of EQUAL size (7 -> 4 + 3, not 5 + 2). */
function squadrons<T>(list: T[]): T[][] {
  const count = Math.ceil(list.length / SQUADRON);
  const out: T[][] = [];
  let from = 0;
  for (let k = 0; k < count; k += 1) {
    const size = Math.ceil((list.length - from) / (count - k));
    out.push(list.slice(from, from + size));
    from += size;
  }
  return out;
}

/** Places in a V (px, inside the squadron's box): the leader in front, wingmen alternating. */
function wingPlaces(n: number, slot: number, side: "left" | "right") {
  const steps = Array.from({ length: n }, (_, i) => {
    const k = Math.ceil(i / 2);
    return { back: k, lat: i === 0 ? 0 : i % 2 === 1 ? -k : k };
  });
  const maxBack = Math.max(...steps.map((s) => s.back));
  const minLat = Math.min(...steps.map((s) => s.lat));
  const maxLat = Math.max(...steps.map((s) => s.lat));
  return {
    places: steps.map((s) => ({
      x: Math.round((side === "left" ? maxBack - s.back : s.back) * WING_BACK * slot),
      y: Math.round((s.lat - minLat) * WING_SIDE * slot),
    })),
    width: Math.round(slot + maxBack * WING_BACK * slot),
    height: Math.round(slot + (maxLat - minLat) * WING_SIDE * slot),
  };
}

/**
 * A rank of fighters laid out FLAT: every fighter gets a position (px) in the rank's box and the
 * squadrons (1-2 columns of Vs) are only arithmetic. A `div` per squadron would remount fighters
 * when the squadrons are split again after losses.
 */
export function wingRank(
  list: { ship: { id: string } }[],
  fit: number,
  side: "left" | "right",
  maxCols = 2,
) {
  const groups = squadrons(list);
  const cols = groups.length > 2 ? maxCols : 1;
  const slot = Math.round(shipSize("ff") * fit);
  const wings = groups.map((group) => wingPlaces(group.length, slot, side));
  const gapX = Math.round(20 * fit);
  const gapY = Math.round(16 * fit);
  const shift = cols === 2 ? Math.round(30 * fit) : 0;
  const rows = Math.ceil(groups.length / cols);
  const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);
  const colW = Array.from({ length: cols }, (_, c) =>
    Math.max(0, ...wings.filter((_, g) => g % cols === c).map((w) => w.width)),
  );
  const rowH = Array.from({ length: rows }, (_, r) =>
    Math.max(0, ...wings.filter((_, g) => Math.floor(g / cols) === r).map((w) => w.height)),
  );
  const places = new Map<string, { x: number; y: number; sq: number }>();
  groups.forEach((group, g) => {
    const c = g % cols;
    const r = Math.floor(g / cols);
    const wing = wings[g];
    const ox = sum(colW.slice(0, c)) + c * gapX + Math.round((colW[c] - wing.width) / 2);
    const oy =
      sum(rowH.slice(0, r)) +
      r * gapY +
      Math.round((rowH[r] - wing.height) / 2) +
      (c === 1 ? shift : 0);
    group.forEach((view, i) => {
      places.set(view.ship.id, { x: ox + wing.places[i].x, y: oy + wing.places[i].y, sq: g });
    });
  });
  return {
    places,
    width: sum(colW) + (cols - 1) * gapX,
    height: sum(rowH) + (rows - 1) * gapY + shift,
  };
}

export type RankPlan = {
  layout: RankLayout;
  cols: number;
  /** Width of one grid cell / of the whole rank (px). */
  cell: number;
  width: number;
  height: number;
  /** Room kept free under the rank (px): the unit table stands there. */
  clear: number;
  rowGap: number;
  /** Every second column of a grid stands this much lower (checkerboard). */
  stagger: number;
  /** Size (and light) of this line against the front line: 1 = front. */
  depth: number;
  /** How far a ship may stand off its exact place (px): a loose formation, not a grid. */
  loose: { x: number; y: number };
};

export type FormationPlan = {
  /** Common scale of all ships (1 = `SHIP_SIZE`). */
  fit: number;
  /** Name plates under special ships (off when the ships are smaller than their names). */
  labels: boolean;
  rankGap: number;
  /** By rank number (`ranks().no`). */
  ranks: Map<number, RankPlan>;
  width: number;
  height: number;
};

export type FormationBox = { width: number; height: number; table?: { width: number; height: number } };

type TagOf = (asyncId: string) => "flagship" | "faction" | null;

function planRank(
  no: number,
  list: Placed[],
  scale: number,
  perCol: number,
  tagOf: TagOf,
  labels: boolean,
  maxHeight: number,
): RankPlan {
  const depth = 1 - no * DEPTH_STEP;
  const fit = scale * depth;
  const loose = { x: 0, y: 0 };
  if (list[0].ship.asyncId === "ff" && list.length > 2) {
    // Squadrons stack in one column where the height allows it, else in two.
    const tall = wingRank(list, fit, "left", 1);
    const cols = tall.height <= maxHeight ? 1 : 2;
    const { width, height } = cols === 1 ? tall : wingRank(list, fit, "left", 2);
    return { layout: "wing", cols, cell: width, width, height, clear: 0, rowGap: 0, stagger: 0, depth, loose };
  }
  const cols = Math.min(MAX_COLS, Math.max(1, Math.ceil(list.length / perCol)));
  const rows = Math.ceil(list.length / cols);
  const rowGap = Math.round(ROW_GAP * fit);
  const tags = list.map(({ ship }) => (labels ? tagOf(ship.asyncId) : null));
  const heights = list.map(
    ({ ship }, i) =>
      Math.round(shipSize(ship.asyncId) * fit * hullRatio(ship.asyncId)) + FOOT[tags[i] ?? "none"],
  );
  const cell = Math.max(
    ...list.map(({ ship }, i) =>
      Math.max(Math.round(shipSize(ship.asyncId) * fit), tags[i] ? LABEL_WIDTH : 0),
    ),
  );
  if (cols === 1) {
    return {
      layout: "column",
      cols,
      cell,
      width: cell + Math.round(((list.length - 1) / 2) * ARC * fit),
      height: heights.reduce((a, b) => a + b, 0) + (rows - 1) * rowGap,
      clear: 0,
      rowGap,
      stagger: 0,
      depth,
      loose,
    };
  }
  const tallest = Math.max(...heights);
  const stagger = Math.round(tallest * 0.3);
  return {
    layout: "grid",
    cols,
    cell,
    width: cols * cell + (cols - 1) * COL_GAP,
    height: rows * tallest + (rows - 1) * rowGap + stagger,
    clear: 0,
    rowGap,
    stagger,
    depth,
    loose,
  };
}

function planAt(
  groups: { no: number; list: Placed[] }[],
  fit: number,
  perCol: number,
  tagOf: TagOf,
  labels: boolean,
  maxHeight = Infinity,
): FormationPlan {
  const plans = new Map(
    groups.map(({ no, list }) => [no, planRank(no, list, fit, perCol, tagOf, labels, maxHeight)]),
  );
  const all = [...plans.values()];
  return {
    fit,
    labels,
    rankGap: RANK_GAP,
    ranks: plans,
    width: all.reduce((sum, r) => sum + r.width, 0) + (all.length - 1) * RANK_GAP,
    height: Math.max(0, ...all.map((r) => r.height)),
  };
}

/** The largest scale at which the fleet fits `box`, for one column length (`perCol`). */
function fitAt(
  groups: { no: number; list: Placed[] }[],
  box: { width: number; height: number },
  cap: number,
  perCol: number,
  tagOf: TagOf,
  labels: boolean,
): FormationPlan {
  let low = MIN_FIT;
  let high = cap;
  const fits = (plan: FormationPlan) => plan.width <= box.width && plan.height <= box.height;
  const at = (fit: number) => planAt(groups, fit, perCol, tagOf, labels, box.height);
  let best = at(cap);
  if (fits(best)) return best;
  best = at(low);
  for (let i = 0; i < 9; i += 1) {
    const mid = (low + high) / 2;
    const plan = at(mid);
    if (fits(plan)) {
      low = mid;
      best = plan;
    } else {
      high = mid;
    }
  }
  return best;
}

/**
 * Lays the fleet out in `box` (the free area of the panel). The unit table takes the lower outer corner of it: ranks over
 * the table end above it, the others go down to the edge of the box. The ships are sized for the height above the table;
 * the room beside it only spreads them further apart (user decision 2026-12-24). Long ranks break into up to four
 * columns when that makes the ships larger; the space that is left is shared out between the ships,
 * so a small fleet spreads over the field in a loose, deep formation.
 *
 * The plan is kept by everything its geometry depends on: the unit types in rank order, the box and
 * the name plates of each ship. The battle window renders again on every state read with a new
 * `views` array, and planning a 25 v 25 fleet costs 10-15 ms (T-0052: a roll without losses changes
 * neither the types nor the box, so it must not plan the formation again).
 */
export function planFormation(
  views: Placed[],
  box: FormationBox | null,
  tagOf: TagOf = () => null,
): FormationPlan {
  const key = planKey(views, box, tagOf);
  const kept = PLANS.get(key);
  if (kept) {
    // Recency: the two fleets of the battle stay, an older composition is pushed out.
    PLANS.delete(key);
    PLANS.set(key, kept);
    return kept;
  }
  const plan = planAtBox(views, box, tagOf);
  PLANS.set(key, plan);
  if (PLANS.size > PLAN_LIMIT) {
    const oldest = PLANS.keys().next().value;
    if (oldest !== undefined) PLANS.delete(oldest);
  }
  return plan;
}

/** Plans kept for the last fleets (a battle has two; a new composition gets its own). */
const PLAN_LIMIT = 8;
const PLANS = new Map<string, FormationPlan>();

/** Drops the kept plans. Tests only: the store is module-wide, one test must not see another's. */
export function forgetFormationPlans(): void {
  PLANS.clear();
}

function planKey(views: Placed[], box: FormationBox | null, tagOf: TagOf) {
  const where = box ? `${box.width}x${box.height}/${box.table?.width ?? 0}x${box.table?.height ?? 0}` : "-";
  const units = views.map(({ ship }) => `${ship.asyncId}:${tagOf(ship.asyncId) ?? ""}`).join(",");
  return `${where}|${units}`;
}

function planAtBox(
  views: Placed[],
  box: FormationBox | null,
  tagOf: TagOf,
): FormationPlan {
  const groups = ranks(views);
  if (groups.length === 0 || !box || box.width <= 0) {
    return planAt(groups, 1, Infinity, tagOf, true);
  }
  const area = {
    width: Math.min(box.width * FILL, box.width - 2 * VICTORY_STEP),
    height: Math.max(MIN_ROOM, box.height - (box.table?.height ?? 0)) * FILL,
  };
  const longest = Math.max(...groups.map((g) => g.list.length));
  const search = (labels: boolean) => {
    let best = fitAt(groups, area, MAX_FIT, longest, tagOf, labels);
    for (let perCol = longest - 1; perCol >= 1; perCol -= 1) {
      const plan = fitAt(groups, area, MAX_FIT, perCol, tagOf, labels);
      // More columns only for a clear gain: one line of ships reads best.
      if (plan.fit > best.fit * 1.08) best = plan;
    }
    return best;
  };
  let plan = search(true);
  if (plan.fit < LABEL_MIN_FIT) plan = search(false);

  const count = plan.ranks.size;
  const spareW = Math.max(0, area.width - plan.width);
  const rankGap = Math.min(RANK_GAP + spareW / (count + 1), RANK_GAP + 92 * plan.fit);
  const spareX = Math.max(0, spareW - (count - 1) * (rankGap - RANK_GAP)) / (count + 1);
  // From the outer edge to the front: which ranks stand over the unit table.
  let edge = (box.width - plan.width - (rankGap - RANK_GAP) * (count - 1)) / 2;
  for (const { no, list } of [...groups].reverse()) {
    const rank = plan.ranks.get(no)!;
    if (box.table && edge < box.table.width + TABLE_GAP) rank.clear = box.table.height;
    edge += rank.width + rankGap;
    rank.loose.x = Math.floor(Math.min(spareX / 2, 22));
    if (rank.layout === "wing") continue;
    const rows = Math.ceil(list.length / rank.cols);
    const spareH = Math.max(0, (box.height - rank.clear) * FILL - rank.height);
    // Half a gap stays free above the first ship and below the last one together.
    const extra = Math.floor(spareH / (rows - 0.5));
    rank.loose.y = Math.floor(Math.min(extra / 3, (spareH - extra * (rows - 1)) / 2, 24));
    rank.rowGap += extra;
    rank.height += extra * (rows - 1);
  }
  return {
    ...plan,
    rankGap: Math.floor(rankGap),
    width: plan.width + (Math.floor(rankGap) - RANK_GAP) * (count - 1),
    height: Math.max(...[...plan.ranks.values()].map((r) => r.height)),
  };
}
