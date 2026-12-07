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
  // Faction infantry (T-0141): no engines (ground forces); a small size step, II larger.
  // Looks in BattleOverlay.module.css under `data-inf` (Letani / Legionnaire / Spec Ops).
  arborec_infantry: { engine: { 1: 1, 2: 1 }, battleScale: { 1: 1.04, 2: 1.1 } },
  mahact_infantry: { engine: { 1: 1, 2: 1 }, battleScale: { 1: 1.04, 2: 1.1 } },
  sol_infantry: { engine: { 1: 1, 2: 1 }, battleScale: { 1: 1.04, 2: 1.1 } },
  // Faction destroyers (T-0142); looks under `data-dd` (BattleOverlay / FlightEngines CSS).
  // Strike Wing Alpha (Argent): steady gold drive, a little longer on II.
  argent_destroyer: { engine: { 1: 1.2, 2: 1.45 }, battleScale: { 1: 1.04, 2: 1.1 } },
  // Exile (Crimson): baffled exhaust (exile2 "baffled exhaust ports"): short and dim, II shorter.
  crimson_destroyer: { engine: { 1: 0.6, 2: 0.45 }, battleScale: { 1: 1.04, 2: 1.1 } },
  // Linkship (Ral Nel, move 3/4): the longest, fastest-flickering destroyer drive.
  ralnel_destroyer: { engine: { 1: 1.45, 2: 1.8 }, battleScale: { 1: 1.04, 2: 1.1 } },
  // Faction space docks (T-0143): no combat value, so never in the battle window (scale 1).
  // Looks under `data-dock` (DockForge / DockThrusters CSS) and `data-faction-unit` (map halo).
  // Floating Factory (Saar, move 1 / 2): salvaged thrusters; II "massive maneuvering thrusters".
  saar_spacedock: { engine: { 1: 1, 2: 1.6 }, battleScale: { 1: 1, 2: 1 } },
  // Dimensional Tear (Cabal) and 4X41C "Helios" (Bastion) never move and never fight: no row
  // (the defaults are 1); their look is the production moment only.
  // Faction cruisers and the Hel-Titan (T-0144); looks under `data-ca` / `data-pd`.
  // Saturn Engine (Titans, move 2 / 3): an ancient fusion core at flank speed, II longer.
  titans_cruiser: { engine: { 1: 1.25, 2: 1.6 }, battleScale: { 1: 1.05, 2: 1.12 } },
  // Corsair (Mentak): a single, third cruiser level - longer and larger than any cruiser II.
  mentak_cruiser3: { engine: { 1: 1.5, 2: 1.5 }, battleScale: { 1: 1.12, 2: 1.12 } },
  // Hel-Titan (Titans PDS, a ground force too): a stone monolith, no engines; II larger.
  titans_pds: { engine: { 1: 1, 2: 1 }, battleScale: { 1: 1.06, 2: 1.14 } },
  // Heavy ships (T-0145); looks under `data-exo` / `data-proto`.
  // Exotrireme (Sardakk, move 1 / 2): I a short, heavy ember drive; II "locked the main thrusters to
  // full burn" (exo2) - the longest dreadnought drive. The "blunt instrument" is the largest dreadnought.
  sardakk_dreadnought: { engine: { 1: 1.05, 2: 2.1 }, battleScale: { 1: 1.08, 2: 1.17 } },
  // Prototype War Sun (Muaat): no engines (a war sun travels through its star forge); II larger.
  muaat_warsun: { engine: { 1: 1, 2: 1 }, battleScale: { 1: 1.04, 2: 1.12 } },
  "tf-pws": { engine: { 1: 1, 2: 1 }, battleScale: { 1: 1.04, 2: 1.12 } },
  // Carrier and fighter (T-0146); looks under `data-cv` / `data-hcf`.
  // Advanced Carrier (Sol, move 1 / 2): four steady sun-yellow hauler drives, II longer ("haul entire
  // regiments"; ac2 "ugly as a brick and twice as stubborn" - the larger hull).
  sol_carrier: { engine: { 1: 1.15, 2: 1.45 }, battleScale: { 1: 1.05, 2: 1.12 } },
  // Hybrid Crystal Fighter (Naalu): no engines (fighters have none); a small size step, many on screen.
  naalu_fighter: { engine: { 1: 1, 2: 1 }, battleScale: { 1: 1.03, 2: 1.08 } },
};

/** Flame length factor of a faction unit at its version (1 = the base type's engines). */
export function engineLengthFactor(unit: FactionUnitKey): number {
  return unit ? (FACTION_MOTION[unit.unitId]?.engine[unit.level] ?? 1) : 1;
}

/** Hull size factor in the battle window (1 = the plain sprite). */
export function battleScaleOf(unit: FactionUnitKey): number {
  return unit ? (FACTION_MOTION[unit.unitId]?.battleScale[unit.level] ?? 1) : 1;
}
