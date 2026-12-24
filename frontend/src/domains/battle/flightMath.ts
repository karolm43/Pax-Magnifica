/**
 * Shared ground of the battle manoeuvres: the field, a unit in it, borders, seeds and easings.
 *
 * Everything is planned in the unit's own frame relative to its place in the formation (`home`):
 * `f` = forward (towards the enemy), `l` = down the screen. Both sides fly the same code, mirrored
 * by `dirOf`. The angle of a hull is 0 while its bow points at the enemy (`flightBody.ts`).
 */

export type Side = "left" | "right";
export type Sides<T> = Record<Side, T>;
export type Vec = { x: number; y: number };
export type Pose = { f: number; l: number };

/** The battlefield in px (origin = the field's corner); `top`/`bottom` bound the formations. */
export type Field = {
  width: number;
  height: number;
  top: number;
  /** Lower edge of the formation of each side: the hand, folded or open. */
  bottom: Record<Side, number>;
  /** The unit table in the lower outer corner of each side: its upper edge and its reach from the outer edge. */
  tables?: Partial<Record<Side, { top: number; reach: number }>>;
  /** The centre column covers the middle: fighters cross behind it in a straight line, nobody stays there. */
  plate: { left: number; right: number; top: number; bottom: number } | null;
};

/** A large ship that fighters cover, and the place in front of it where they do not hide others. */
export type Ward = { key: string; post: Vec };

export type Squad = {
  key: string;
  /** Number of the wing on its side: no two wings of a side have the same orders. */
  no: number;
  /** Middle of the V and the distance from it to the outer edge of the wing. */
  home: Vec;
  reach: number;
  /** Place in the wing (0 = leader) and its size. */
  index: number;
  count: number;
  /** Place from top to bottom, for a line abreast in which nobody crosses. */
  row: number;
  wards: Ward[];
};

export type Craft = {
  /** `${side}:${ship id}` - stable over the battle, seeds every choice. */
  key: string;
  side: Side;
  asyncId: string;
  baseType: string;
  size: number;
  home: Vec;
  /** Fighters fly as a wing. */
  squad?: Squad;
  /** From the centre down to the lower end of the hit point bar / name plate (px). */
  foot: number;
  /** Free space around the place in the formation (px), see `withRoom`. */
  room: number;
};

export const HOME: Pose = { f: 0, l: 0 };
export const dirOf = (side: Side) => (side === "left" ? 1 : -1);

/** Field position of a pose. */
export function toField(craft: Craft, pose: Pose): Vec {
  return { x: craft.home.x + dirOf(craft.side) * pose.f, y: craft.home.y + pose.l };
}

/** Way from beside a unit table to above it (px): a unit climbs over it on a slope, not on a step. */
const TABLE_SLOPE = 160;

/** Lowest edge of the free field on one side at `x`. */
function bottomAt(field: Field, side: Side, x: number): number {
  const bottom = field.bottom[side];
  const table = field.tables?.[side];
  if (!table || table.top >= bottom) return bottom;
  const beside = (side === "left" ? x : field.width - x) - table.reach;
  return table.top + (bottom - table.top) * clamp(beside / TABLE_SLOPE, 0, 1);
}

/** Lowest y for the centre of a unit at `x`: nothing flies over a unit table, also not the enemy's. */
export function floorAt(craft: Craft, field: Field, x: number): number {
  const [left, right] = [bottomAt(field, "left", x), bottomAt(field, "right", x)];
  const edge = field.plate ?? { left: field.width * 0.4, right: field.width * 0.6 };
  const u = clamp((x - edge.left) / Math.max(1, edge.right - edge.left), 0, 1);
  return left + (right - left) * u - craft.foot;
}

/** Keeps a pose of this unit above the unit tables. A place in the formation that lies lower is allowed, but only
 *  there: nobody crosses the enemy's table at the height of its own place. */
export function aboveTable(craft: Craft, field: Field): (pose: Pose) => Pose {
  const low = Math.max(0, craft.home.y - floorAt(craft, field, craft.home.x));
  return (pose) => {
    const x = craft.home.x + dirOf(craft.side) * pose.f;
    const near = 1 - clamp(Math.abs(pose.f) / (craft.size * 2), 0, 1);
    const most = floorAt(craft, field, x) - craft.home.y + low * near;
    return pose.l > most ? { ...pose, l: most } : pose;
  };
}

/** Where this ship may be: under the headers, above the unit tables, off the centre column. */
export function freeSpace(craft: Craft, field: Field): (pose: Pose) => Pose {
  const above = aboveTable(craft, field);
  const top = Math.min(0, field.top + craft.size * 0.36 - craft.home.y);
  // Fighters pass behind the centre column; nobody else goes there.
  const front = isFighter(craft) ? Infinity : limits(craft, craft.home, field, craft.size / 2 + 2).front;
  return (pose) => {
    const { f, l } = above(pose);
    return { f: Math.min(front, f), l: Math.max(top, l) };
  };
}

/** Stable pseudo-random number in [0, 1) from a text and a salt. */
export function seeded(text: string, salt: number): number {
  let h = (salt + 1) * 2654435761;
  for (let i = 0; i < text.length; i += 1) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  h = Math.imul(h ^ (h >>> 15), 2246822507);
  h ^= h >>> 13;
  return (h >>> 0) / 4294967296;
}
export const between = (text: string, salt: number, min: number, max: number) =>
  min + seeded(text, salt) * (max - min);
export const sign = (text: string, salt: number) => (seeded(text, salt) < 0.5 ? -1 : 1);
export const clamp = (v: number, min: number, max: number) => Math.max(min, Math.min(max, v));
export const smooth = (u: number) => {
  const c = clamp(u, 0, 1);
  return c * c * (3 - 2 * c);
};
const CAPITAL = new Set(["cv", "dn", "fs", "ws"]);
export const isCapital = (c: Craft) => CAPITAL.has(c.asyncId);
export const isGround = (c: Craft) => c.asyncId === "gf" || c.asyncId === "mf";
export const isFighter = (c: Craft) => c.asyncId === "ff";

/** How much of a drift each unit can take before it would touch its neighbour. */
export function withRoom(crafts: Craft[]): Craft[] {
  return crafts.map((c) => {
    let room = 60;
    for (const o of crafts) {
      if (o === c || o.side !== c.side || isFighter(o)) continue;
      const gap = Math.hypot(o.home.x - c.home.x, o.home.y - c.home.y) - (o.size + c.size) * 0.42;
      room = Math.min(room, gap / 2);
    }
    return { ...c, room: clamp(room, 4, 60) };
  });
}

/** Half the height of a wing in a line that weaves, and the width it needs. */
const SCREEN = { tall: 110, wide: 24 };

/** The free gap between the ranks nearest to the bow of `ship`. */
function postOf(ship: Craft, ships: Craft[]): Vec {
  const dir = dirOf(ship.side);
  const gapAt = (x: number) =>
    Math.min(
      30,
      ...ships
        .filter((o) => Math.abs(o.home.y - ship.home.y) < SCREEN.tall + o.size * 0.3)
        .map((o) => Math.abs(o.home.x - x) - o.size / 2 - SCREEN.wide),
    );
  let best = { x: ship.home.x, gap: -Infinity };
  for (let way = ship.size / 2 + 34; way <= ship.size / 2 + 230; way += 12) {
    const x = ship.home.x + dir * way;
    const gap = gapAt(x);
    if (gap > best.gap + 4) best = { x, gap };
  }
  return { x: best.x, y: ship.home.y };
}

/** Puts the fighters of one side into their wings. `noOf` = number of a fighter's wing. */
export function withSquads(crafts: Craft[], noOf: (craft: Craft, i: number) => number): Craft[] {
  const ships = crafts.filter((c) => !isFighter(c) && !isGround(c));
  const capitals = ships.filter(isCapital);
  const wards = (capitals.length > 0 ? capitals : ships).map((c) => ({ key: c.key, post: postOf(c, ships) }));
  const wings = new Map<number, Craft[]>();
  crafts.forEach((c, i) => {
    if (isFighter(c)) wings.set(noOf(c, i), [...(wings.get(noOf(c, i)) ?? []), c]);
  });
  const squads = new Map<string, Squad>();
  for (const [no, list] of wings) {
    const mean = (pick: (c: Craft) => number) => list.reduce((s, c) => s + pick(c), 0) / list.length;
    const home = { x: mean((c) => c.home.x), y: mean((c) => c.home.y) };
    const reach = Math.max(
      ...list.map((c) => Math.hypot(c.home.x - home.x, c.home.y - home.y) + c.size / 2),
    );
    const rows = [...list].sort((a, b) => a.home.y - b.home.y);
    list.forEach((c, index) =>
      squads.set(c.key, {
        key: `${c.side}/${no}`,
        no,
        home,
        reach,
        index,
        count: list.length,
        row: rows.indexOf(c),
        wards,
      }),
    );
  }
  return crafts.map((c) => {
    const squad = squads.get(c.key);
    return squad ? { ...c, squad } : c;
  });
}

/** Distances from `from` to the edges of the side's own half, in the unit's frame. */
export function limits(craft: Craft, from: Vec, field: Field, margin: number) {
  const edge = field.plate ?? { left: field.width / 2, right: field.width / 2 };
  const front = craft.side === "left" ? edge.left - from.x : from.x - edge.right;
  const back = craft.side === "left" ? from.x : field.width - from.x;
  return {
    front: Math.max(0, front - margin),
    back: Math.max(0, back - margin),
    up: Math.max(0, from.y - field.top - margin),
    down: Math.max(0, bottomAt(field, craft.side, from.x) - from.y - Math.max(margin, craft.foot + 4)),
  };
}
