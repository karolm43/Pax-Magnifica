import type { Tile } from "@/entities/game/types";
import type { MapPick, MapTargetKind } from "@/state/appStore";

/** One keyboard-reachable pick target (a system hex or a planet) with its map centre. */
export type PickTarget = {
  /** Unique within one pick: `system:<position>` or `planet:<id>`. */
  key: string;
  kind: MapTargetKind;
  /** Position (system) or planet id (planet): what `MapPick.onPick` expects. */
  target: string;
  /** Tile that holds the target (its position); used for scroll/highlight. */
  position: string;
  label: string;
  x: number;
  y: number;
};

export type Direction = "left" | "right" | "up" | "down";

type Names = {
  systemName: (tile: Tile) => string;
  planetName: (planetId: string) => string;
};

/**
 * Targets of the active pick, ordered the way the map reads (top to bottom, left to right) so
 * that Tab / "first target" is stable. Unknown systems/planets (not on the board) are skipped.
 */
export function buildPickTargets(pick: MapPick, tiles: Tile[], names: Names): PickTarget[] {
  const out: PickTarget[] = [];
  const systems = new Set(pick.systems);
  const planets = new Set(pick.planets);
  for (const tile of tiles) {
    const x = tile.properties.x;
    const y = tile.properties.y;
    if (systems.has(tile.position)) {
      out.push({
        key: `system:${tile.position}`,
        kind: "system",
        target: tile.position,
        position: tile.position,
        label: `${names.systemName(tile)} (system ${tile.position})`,
        x,
        y,
      });
    }
    for (const planetId of Object.keys(tile.planets ?? {})) {
      if (!planets.has(planetId)) continue;
      out.push({
        key: `planet:${planetId}`,
        kind: "planet",
        target: planetId,
        position: tile.position,
        label: `${names.planetName(planetId)} (system ${tile.position})`,
        x,
        y,
      });
    }
  }
  return out.sort((a, b) => a.y - b.y || a.x - b.x || a.key.localeCompare(b.key));
}

const VECTOR: Record<Direction, { x: number; y: number }> = {
  left: { x: -1, y: 0 },
  right: { x: 1, y: 0 },
  up: { x: 0, y: -1 },
  down: { x: 0, y: 1 },
};

/**
 * Roving focus along the map: the nearest other target in the pressed direction (within a
 * 60-degree-per-side cone around the arrow, which is wider than a hex step so sparse target
 * sets are still reachable). Targets on the same tile (a system + its planets) count as
 * distance 0 and are stepped through in list order. Returns null when nothing lies that way.
 */
export function nextPickTarget(
  targets: PickTarget[],
  currentKey: string,
  direction: Direction,
): PickTarget | null {
  const current = targets.find((t) => t.key === currentKey);
  if (!current) return targets[0] ?? null;
  const dir = VECTOR[direction];

  // Same tile: step through the targets stacked on it first (planets of one system).
  const sameTile = targets.filter((t) => t.position === current.position);
  if (sameTile.length > 1 && (direction === "down" || direction === "right")) {
    const i = sameTile.findIndex((t) => t.key === currentKey);
    if (i < sameTile.length - 1) return sameTile[i + 1];
  }
  if (sameTile.length > 1 && (direction === "up" || direction === "left")) {
    const i = sameTile.findIndex((t) => t.key === currentKey);
    if (i > 0) return sameTile[i - 1];
  }

  let best: PickTarget | null = null;
  let bestScore = Infinity;
  for (const t of targets) {
    if (t.position === current.position) continue;
    const dx = t.x - current.x;
    const dy = t.y - current.y;
    const dist = Math.hypot(dx, dy);
    if (dist === 0) continue;
    const cos = (dx * dir.x + dy * dir.y) / dist;
    if (cos < 0.5) continue; // outside the 60-degree cone
    // Prefer near targets, and among equals the ones better aligned with the arrow.
    const score = dist * (2 - cos);
    if (score < bestScore) {
      bestScore = score;
      best = t;
    }
  }
  return best;
}
