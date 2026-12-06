import type { GameData } from "@/entities/game/types";
import type { MapUnitTransition } from "@/entities/replay/types";
import { getRenderedStackFootprint } from "@/entities/geometry/renderedStackGeometry";
import { dockLookOf, resolveFactionUnit, type DockLook } from "@/shared/ui/Unit/factionUnit";

/** `ffac:1`, `tear:2`, ... (`dockLookOf`). */
export type DockLookKey = `${DockLook}:${1 | 2}`;

/** The production moment of one faction dock: where it is drawn, its look and its start. */
export type DockForge = {
  key: string;
  faction: string;
  look: DockLookKey;
  x: number;
  y: number;
  /** First produced unit of this system and faction appears here (its `added` delay). */
  delayMs: number;
};

/**
 * Lead time of the production moment before the first produced unit pops in: the dock is seen
 * to work first, then the unit appears (`mapTransitionAdded` in UnitStack.module.css).
 */
export const FORGE_LEAD_MS = 320;

/**
 * Length of each forge from its start, the longest part with its stagger included
 * (`domains/map/components/layers/DockForge.module.css`): Floating Factory welds 1.5 s / 2 s
 * + 140 ms per weld; Dimensional Tear debris 150 ms + 1.4 s / 1.8 s + 70 ms per speck, II haze
 * 2.6 s; Helios rails 1.6 s / 2.1 s + 90 ms per rail.
 */
export const FORGE_MS: Record<DockLookKey, number> = {
  "ffac:1": 1780,
  "ffac:2": 2560,
  "tear:1": 1760,
  "tear:2": 2600,
  "helios:1": 1690,
  "helios:2": 2370,
};

const DOCK = "sd";

/** System of a map transition (`mapUnitLocationKey`: position first). */
function positionOf(transition: MapUnitTransition): string {
  return transition.locationKey.split("\u0000")[0] ?? "";
}

/** A produced unit on the board: an `added` unit stack (not a token or attachment). */
function isProducedUnit(transition: MapUnitTransition): boolean {
  return (
    transition.kind === "added" &&
    !transition.residualAsset &&
    transition.stack.entityType === "unit"
  );
}

/** Start of a forge on the replay timeline (ms). */
export function forgeStartMs(forge: Pick<DockForge, "delayMs">): number {
  return Math.max(0, forge.delayMs - FORGE_LEAD_MS);
}

/** Moment the last forge of a replay ends (0 = none): the replay must run until then. */
export function forgesEndMs(forges: readonly DockForge[]): number {
  return Math.max(0, ...forges.map((forge) => forgeStartMs(forge) + FORGE_MS[forge.look]));
}

/**
 * Production moments of U1 faction docks (T-0143) in a map replay: units of a faction appear
 * (`added`) in a system that holds that faction's own dock (Floating Factory, Dimensional Tear,
 * 4X41C "Helios"). One moment per system and faction, drawn on the dock, starting with the first
 * produced unit. A dock that is itself placed in this replay plays nothing (it did not produce).
 */
export function planDockForges(
  transitions: readonly MapUnitTransition[],
  data: Pick<GameData, "tiles" | "playerData"> | undefined,
): DockForge[] {
  if (!data?.tiles) return [];
  const groups = new Map<string, { position: string; faction: string; delayMs: number; dockAdded: boolean }>();
  for (const transition of transitions) {
    if (!isProducedUnit(transition)) continue;
    const position = positionOf(transition);
    const faction = transition.stack.faction;
    const key = `${position}|${faction}`;
    const group = groups.get(key) ?? { position, faction, delayMs: Infinity, dockAdded: false };
    if (transition.stack.entityId === DOCK) group.dockAdded = true;
    else group.delayMs = Math.min(group.delayMs, transition.delayMs ?? 0);
    groups.set(key, group);
  }
  const forges: DockForge[] = [];
  for (const [key, group] of groups) {
    if (group.dockAdded || !Number.isFinite(group.delayMs)) continue;
    const tile = data.tiles[group.position];
    const dock = tile?.entityPlacements.find(
      (stack) =>
        stack.entityType === "unit" && stack.entityId === DOCK && stack.faction === group.faction,
    );
    if (!tile || !dock) continue;
    const player = data.playerData?.find((p) => p.faction === group.faction);
    const look = dockLookOf(resolveFactionUnit(DOCK, group.faction, player));
    if (!look) continue;
    const footprint = getRenderedStackFootprint(dock);
    forges.push({
      key,
      faction: group.faction,
      look,
      x: tile.properties.x + dock.x + (footprint.left + footprint.right) / 2,
      y: tile.properties.y + dock.y + (footprint.top + footprint.bottom) / 2,
      delayMs: group.delayMs,
    });
  }
  return forges;
}

/** Look of the dock that produced this `added` stack, or null (`planDockForges`). */
export function forgeLookFor(
  transition: MapUnitTransition,
  forges: readonly DockForge[],
): DockLookKey | null {
  if (!isProducedUnit(transition) || transition.stack.entityId === DOCK) return null;
  const key = `${positionOf(transition)}|${transition.stack.faction}`;
  return forges.find((forge) => forge.key === key)?.look ?? null;
}
