import type { Tile } from "@/entities/game/types";
import { TILE_HEIGHT, TILE_WIDTH } from "@/entities/geometry/tilePositioning";
import { parsePlanetsFromCoords } from "@/entities/positioning/coordinateUtils";
import { getRenderedStackFootprint } from "@/entities/geometry/renderedStackGeometry";
import { createBounds, intersectionArea } from "@/entities/positioning/groundLayoutGeometry";
import type { Bounds } from "@/entities/positioning/groundLayoutTypes";
import { takenBoxes } from "./legionSpots";

/** Corner radius of the band's outer and inner edge (the tile's own corner radius is `TILE_WIDTH / 2`). */
export const RIM = { outer: TILE_WIDTH / 2 - 4, inner: TILE_WIDTH / 2 - 30 };
/** Pieces along each of the six hex sides: short, so a free stretch between two things still glasses. */
const PER_SIDE = 10;
/** Gap kept between the glass and a planet disc (px). */
const DISC_CLEARANCE = 3;
const CORNERS = PER_SIDE * 6;

export type RimPiece = {
  /** Outline of the piece, from the tile centre. */
  d: string;
  /** Its outer edge (the line along the system's rim). */
  edge: string;
  /** A fine crack across it, on a few pieces only. */
  crack?: string;
  /** Direction of its middle from the tile centre (deg, 0 = east, clockwise). */
  angle: number;
  /** It runs under a unit stack: drawn faint there, so the units read through (the layer is on top). */
  under?: true;
};

/** Corner `n` of the band on a hex of corner radius `r`, jittered by fixed numbers (rock, not a ruler). */
function corner(n: number, r: number, wobble: number): [number, number] {
  const k = Math.floor(n / PER_SIDE) % 6;
  const t = (n % PER_SIDE) / PER_SIDE;
  const a0 = (Math.PI / 3) * k;
  const a1 = (Math.PI / 3) * (k + 1);
  const x = r * (Math.cos(a0) + (Math.cos(a1) - Math.cos(a0)) * t);
  const y = r * (Math.sin(a0) + (Math.sin(a1) - Math.sin(a0)) * t);
  // Pushed in or out along the line to the centre.
  const shift = ((((n % CORNERS) * 37) % 9) - 4) / 4 * wobble;
  const len = Math.hypot(x, y);
  return [x + (x / len) * shift, y + (y / len) * shift];
}

const pt = ([x, y]: [number, number]) => `${x.toFixed(1)} ${y.toFixed(1)}`;

function box(points: [number, number][]): Bounds {
  const xs = points.map((p) => p[0] + TILE_WIDTH / 2);
  const ys = points.map((p) => p[1] + TILE_HEIGHT / 2);
  return { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) };
}

/**
 * Saar hero (Armageddon Relay, T-0133): the thin band of glassed rock that the blast leaves along the
 * scorched edge of the system. Pieces of one band round the hex rim share their corners; a piece that
 * would lie on a planet, its name or values or the system number is left out (the same
 * boxes as the Letnev shadows), so the glass never sits on anything a player reads.
 */
export function glassRim(tile: Tile): RimPiece[] {
  // The band passes under unit stacks (they are drawn above it); planets, names, values and the
  // system number stay clear (user, 2026-12-06).
  const taken = takenBoxes(tile, { planetDiscs: false, stacks: false });
  const stacks = (tile.entityPlacements ?? []).map((s) => createBounds(s, getRenderedStackFootprint(s)));
  // Planets are round: the free corners round a disc near the edge still glass.
  const discs = parsePlanetsFromCoords(tile.systemId).map((p) => ({
    x: p.x - TILE_WIDTH / 2,
    y: p.y - TILE_HEIGHT / 2,
    r: p.radius + DISC_CLEARANCE,
  }));
  const onDisc = (points: [number, number][]) =>
    discs.some((d) => points.some(([x, y]) => Math.hypot(x - d.x, y - d.y) < d.r));
  const pieces: RimPiece[] = [];
  for (let n = 0; n < CORNERS; n++) {
    const quad: [number, number][] = [
      corner(n, RIM.outer, 1.5),
      corner(n + 1, RIM.outer, 1.5),
      corner(n + 1, RIM.inner, 5),
      corner(n, RIM.inner, 5),
    ];
    const bounds = box(quad);
    if (taken.some((b) => intersectionArea(bounds, b) > 0)) continue;
    const mx = quad.reduce((s, p) => s + p[0], 0) / 4;
    const my = quad.reduce((s, p) => s + p[1], 0) / 4;
    if (onDisc([...quad, [mx, my]])) continue;
    const mid: [number, number] = [(quad[0][0] + quad[1][0]) / 2, (quad[0][1] + quad[1][1]) / 2];
    pieces.push({
      d: `M ${quad.map(pt).join(" L ")} Z`,
      edge: `M ${pt(quad[0])} L ${pt(quad[1])}`,
      crack: n % 8 === 3 ? `M ${pt(mid)} L ${pt(quad[3])}` : undefined,
      angle: Number(((Math.atan2(my, mx) * 180) / Math.PI).toFixed(1)),
      ...(stacks.some((b) => intersectionArea(bounds, b) > 0) ? { under: true as const } : {}),
    });
  }
  return pieces;
}
