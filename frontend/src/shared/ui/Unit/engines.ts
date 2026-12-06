/**
 * Engine nozzles per ship type, shared by the battle overlay and the map flight replay:
 * offsets across the hull axis (fraction of the ship size), flame length (fraction of the
 * ship size) and thickness (px). War sun has none (it emerges from a wormhole); fighters none.
 */
export const ENGINES: Record<
  string,
  { offsets: number[]; length: number; height: number }
> = {
  dd: { offsets: [0], length: 0.22, height: 5 },
  ca: { offsets: [-0.05, 0.05], length: 0.22, height: 4 },
  cv: { offsets: [-0.12, -0.04, 0.04, 0.12], length: 0.16, height: 3 },
  dn: { offsets: [-0.07, 0.07], length: 0.3, height: 6 },
  fs: { offsets: [-0.1, 0, 0.1], length: 0.34, height: 7 },
};

type Level = 1 | 2;
type FactionUnitKey = { unitId: string; level: Level } | null | undefined;

/**
 * Faction unit motion numbers (rule U1: no hull parts; engines, size in the battle window, shots,
 * entrance, aura), keyed by the version-I faction unit id (`shared/ui/Unit/factionUnit.ts`).
 * `engine` multiplies the base type's flame length; `battleScale` the hull size in the battle
 * window only (the map and the battle unit table draw the plain sprite). Colours, flicker, the
 * entrance and the aura live in CSS under the unit's own data attribute (`data-sdn` for the Super
 * Dreadnought: `BattleOverlay.module.css`, `FlightEngines.module.css`, `UnitStack.module.css`).
 */
export const FACTION_MOTION: Record<
  string,
  { engine: Record<Level, number>; battleScale: Record<Level, number> }
> = {
  // Super Dreadnought (L1Z1X): red plasma drive, II hotter, longer and larger.
  l1z1x_dreadnought: { engine: { 1: 1.3, 2: 1.75 }, battleScale: { 1: 1.06, 2: 1.14 } },
};

/** Flame length factor of a faction unit at its version (1 = the base type's engines). */
export function engineLengthFactor(unit: FactionUnitKey): number {
  return unit ? (FACTION_MOTION[unit.unitId]?.engine[unit.level] ?? 1) : 1;
}

/** Hull size factor in the battle window (1 = the plain sprite). */
export function battleScaleOf(unit: FactionUnitKey): number {
  return unit ? (FACTION_MOTION[unit.unitId]?.battleScale[unit.level] ?? 1) : 1;
}
