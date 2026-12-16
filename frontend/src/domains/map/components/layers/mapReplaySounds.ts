import type { SoundName, SoundOpts } from "@/domains/battle/battleSound";
import { forgeStartMs, type DockForge } from "@/entities/replay/dockForges";
import type {
  MapCombatLaser,
  MapFlightEffect,
  MapUnitTransition,
} from "@/entities/replay/types";

export type PlannedReplaySound = {
  atMs: number;
  name: SoundName;
  opts: SoundOpts;
};

const GROUND_UNITS = new Set(["gf", "mf", "sd", "pd"]);
const HEAVY_SHIPS = new Set(["ws", "fs", "dn"]);
const MAX_VOLLEY_SHOTS = 8;
const MAX_IMPACTS = 6;

function panForX(x: number, centerX: number, halfSpan: number): number {
  if (!Number.isFinite(x) || halfSpan <= 0) return 0;
  return Math.max(-0.75, Math.min(0.75, ((x - centerX) / halfSpan) * 0.75));
}

function boardSpan(
  transitions: readonly MapUnitTransition[],
  lasers: readonly MapCombatLaser[],
  effects: readonly MapFlightEffect[],
  forges: readonly DockForge[],
): { centerX: number; halfSpan: number } {
  const xs: number[] = [];
  for (const t of transitions) xs.push(t.toX);
  for (const l of lasers) xs.push(l.fromX, l.toX);
  for (const e of effects) xs.push(e.x);
  for (const f of forges) xs.push(f.x);
  if (xs.length === 0) return { centerX: 0, halfSpan: 1 };
  const min = Math.min(...xs);
  const max = Math.max(...xs);
  return { centerX: (min + max) / 2, halfSpan: Math.max(300, (max - min) / 2) };
}

/**
 * Schedules battlefield SFX for one map replay (Space Cannon bolts & impacts, fleet
 * warp & arrival, Gravity Rift loss, ground landing, and dock production).
 * War Sun gates (`WarSunGates.tsx`) already play `warSunEnter` on their own.
 */
export function planMapReplaySounds({
  transitions,
  lasers,
  flightEffects,
  forges,
  durationMs,
}: {
  transitions: readonly MapUnitTransition[];
  lasers: readonly MapCombatLaser[];
  flightEffects: readonly MapFlightEffect[];
  forges: readonly DockForge[];
  durationMs: number;
}): PlannedReplaySound[] {
  const cues: PlannedReplaySound[] = [];
  const { centerX, halfSpan } = boardSpan(transitions, lasers, flightEffects, forges);
  const panAt = (x: number) => panForX(x, centerX, halfSpan);

  // 1. Space Cannon & board combat lasers
  for (const laser of lasers.slice(0, MAX_VOLLEY_SHOTS)) {
    const pan = panAt(laser.fromX);
    if (laser.color === "cannon") {
      const heavy = laser.look?.startsWith("ht") ?? false;
      cues.push({
        atMs: Math.max(0, Math.round(laser.delayMs)),
        name: "plasma",
        opts: { pan, heavy, rate: heavy ? 0.86 : 0.92, gain: 0.55 },
      });
    } else {
      cues.push({
        atMs: Math.max(0, Math.round(laser.delayMs)),
        name: "laser",
        opts: { pan, gain: 0.45 },
      });
    }
  }

  // 2. Impacts & Gravity Rift black holes
  let impacts = 0;
  let blackHoles = 0;
  let hasGate = false;
  for (const effect of flightEffects) {
    if (effect.kind === "gateIn" || effect.kind === "gateOut") {
      hasGate = true;
    } else if (effect.kind === "cannonImpact" && impacts < MAX_IMPACTS) {
      impacts += 1;
      const heavy = effect.look?.startsWith("ht") ?? false;
      cues.push({
        atMs: Math.max(0, Math.round(effect.delayMs)),
        name: "impact",
        opts: { pan: panAt(effect.x), heavy, gain: 0.65 },
      });
    } else if (effect.kind === "blackHole" && blackHoles < 3) {
      blackHoles += 1;
      cues.push({
        atMs: Math.max(0, Math.round(effect.delayMs)),
        name: "explosion",
        opts: { pan: panAt(effect.x), heavy: true, gain: 0.55 },
      });
    }
  }

  // 3. Moving fleets (warp & arrival) and ground landings
  const movedUnits = transitions.filter(
    (t) =>
      t.kind === "moved" &&
      t.stack.entityType === "unit" &&
      !t.residualAsset &&
      !t.cargoRide,
  );
  const movedShips = movedUnits.filter(
    (t) => !GROUND_UNITS.has(t.stack.entityId) && !(hasGate && t.stack.entityId === "ws"),
  );
  const movedGround = movedUnits.filter((t) => GROUND_UNITS.has(t.stack.entityId));

  if (movedShips.length > 0) {
    const startMs = Math.min(...movedShips.map((t) => t.delayMs ?? 0));
    const hasHeavy = movedShips.some((t) => HEAVY_SHIPS.has(t.stack.entityId));
    const pan = panAt(movedShips[0].toX);
    cues.push({
      atMs: Math.max(0, Math.round(startMs)),
      name: "warp",
      opts: { pan, gain: 0.5 },
    });
    const allLost =
      blackHoles > 0 &&
      movedShips.every((t) => t.locationKey.startsWith("rift-lost\u0000"));
    if (!allLost) {
      const arriveMs = Math.max(startMs + 450, durationMs - 320);
      cues.push({
        atMs: Math.round(arriveMs),
        name: hasHeavy ? "arriveHeavy" : "arrive",
        opts: { pan, gain: 0.45 },
      });
    }
  } else if (movedGround.length > 0) {
    const startMs = Math.min(...movedGround.map((t) => t.delayMs ?? 0));
    const pan = panAt(movedGround[0].toX);
    cues.push({
      atMs: Math.max(0, Math.round(startMs)),
      name: "dropPod",
      opts: { pan, gain: 0.45 },
    });
    cues.push({
      atMs: Math.max(Math.round(startMs + 350), Math.round(durationMs - 260)),
      name: "podLand",
      opts: { pan, gain: 0.55 },
    });
  }

  // 4. Dock production forges
  for (const forge of forges.slice(0, 3)) {
    cues.push({
      atMs: Math.max(0, Math.round(forgeStartMs(forge))),
      name: "dockForge",
      opts: { pan: panAt(forge.x), gain: 0.55 },
    });
  }

  return cues.sort((a, b) => a.atMs - b.atMs);
}
