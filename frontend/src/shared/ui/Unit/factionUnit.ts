import { units } from "@/entities/data/units";
import { getUnitData } from "@/entities/lookup/units";

/**
 * Rule U1 (docs/ANIMATIONS_PLAN.md, "Shared rules from the user's answers" -> "Final how"): a faction
 * unit that replaces a base unit type is told apart by MOTION only (engines, shot effect, entrance),
 * keyed by the faction unit and its version. The sprite itself stays plain.
 *
 * `unitId` is the version-I id (`l1z1x_dreadnought`) for both versions, so motion tables are keyed
 * per faction unit; `level` is 1, or 2 once the upgrade is owned.
 */
export type FactionUnit = { unitId: string; level: 1 | 2 };

type UnitLike = {
  id: string;
  asyncId?: string;
  baseType?: string;
  faction?: string | null;
  upgradesFromUnitId?: string | null;
};

/** Flagships and mechs already differ per faction: they are out of U1. */
const NOT_U1 = new Set(["flagship", "mech"]);

/**
 * Faction units a player only has once something unlocks them, never by default: the Corsair
 * comes with the flipped breakthrough The Table's Grace (`unitsOwned`, `src/api/web_player_units.py`).
 */
const UNLOCKED_ONLY = new Set(["mentak_cruiser3"]);

/**
 * Faction unit + version of a unit record, or null for a generic unit / flagship / mech.
 * Version II keys by the faction's own version-I id; a unit that upgrades from a
 * *generic* unit instead (the Corsair, `mentak_cruiser3` from `cruiser2`) is its own
 * key — keying it by the generic id would lose the faction look (T-0405).
 */
export function factionUnitOf(unit: UnitLike | null | undefined): FactionUnit | null {
  if (!unit?.faction || NOT_U1.has(unit.baseType ?? "")) return null;
  const from = unit.upgradesFromUnitId;
  return from && from.startsWith(`${unit.faction.toLowerCase()}_`)
    ? { unitId: from, level: 2 }
    : { unitId: unit.id, level: 1 };
}

/**
 * Faction unit of a unit on the board / in the battle window. The version comes from the OWNER's
 * owned units in web-data (`playerData.unitsOwned`, `src/api/web_players.py`), e.g. `l1z1x_dreadnought2`
 * once `sdn2` is researched; this also covers a Nekro player who assimilated an upgrade. Without
 * player data (setup screen, dev page) the faction's own base unit of that type is assumed (version I).
 */
export function resolveFactionUnit(
  unitType: string,
  faction: string | undefined,
  player?: { unitsOwned?: string[] } | null,
): FactionUnit | null {
  const owned = player?.unitsOwned ?? [];
  for (const id of owned) {
    const unit = getUnitData(id);
    if (unit?.asyncId === unitType) return factionUnitOf(unit);
  }
  if (owned.length > 0 || !faction) return null;
  const f = faction.toLowerCase();
  const base = units.filter(
    (u) =>
      u.asyncId === unitType &&
      u.faction?.toLowerCase() === f &&
      !u.upgradesFromUnitId &&
      !UNLOCKED_ONLY.has(u.id),
  );
  const unit = base.find((u) => u.id === `${f}_${u.baseType}`) ?? base[0];
  return factionUnitOf(unit);
}

/** The L1Z1X Super Dreadnought (`assets/data/units/pok.json`; II = `l1z1x_dreadnought2`, tech `sdn2`). */
export const SUPER_DREADNOUGHT = "l1z1x_dreadnought";

/**
 * U1 faction infantry (T-0141), keyed by the version-I id (`assets/data/units/*.json`):
 * Letani Warrior (Arborec), Crimson Legionnaire (Mahact), Spec Ops (Sol).
 */
export const FACTION_INFANTRY = {
  arborec_infantry: "letani",
  mahact_infantry: "legion",
  sol_infantry: "specops",
} as const;

export type InfantryLook = (typeof FACTION_INFANTRY)[keyof typeof FACTION_INFANTRY];

/** Infantry look of a faction unit (`"letani:2"` etc.), or null for every other unit. */
export function infantryLookOf(unit: FactionUnit | null | undefined): `${InfantryLook}:${1 | 2}` | null {
  const look = unit ? FACTION_INFANTRY[unit.unitId as keyof typeof FACTION_INFANTRY] : undefined;
  return look && unit ? `${look}:${unit.level}` : null;
}

/**
 * U1 faction destroyers (T-0142), keyed by the version-I id (`entities/data/units.ts`):
 * Strike Wing Alpha (Argent), Exile (Crimson), Linkship (Ral Nel).
 */
export const FACTION_DESTROYERS = {
  argent_destroyer: "swa",
  crimson_destroyer: "exile",
  ralnel_destroyer: "link",
} as const;

export type DestroyerLook = (typeof FACTION_DESTROYERS)[keyof typeof FACTION_DESTROYERS];

/** Destroyer look of a faction unit (`"exile:2"` etc.), or null for every other unit. */
export function destroyerLookOf(unit: FactionUnit | null | undefined): `${DestroyerLook}:${1 | 2}` | null {
  const look = unit ? FACTION_DESTROYERS[unit.unitId as keyof typeof FACTION_DESTROYERS] : undefined;
  return look && unit ? `${look}:${unit.level}` : null;
}

/**
 * U1 faction space docks (T-0143), keyed by the version-I id (`assets/data/units/pok.json`,
 * `te_units.json`): Floating Factory (Saar), Dimensional Tear (Cabal), 4X41C "Helios" (Bastion).
 * No dock has a combat value, so none appears in the battle window: the look lives in the
 * production moment on the map, the Floating Factory's flight and a faint static II halo.
 */
export const FACTION_DOCKS = {
  saar_spacedock: "ffac",
  cabal_spacedock: "tear",
  bastion_spacedock: "helios",
} as const;

export type DockLook = (typeof FACTION_DOCKS)[keyof typeof FACTION_DOCKS];

/** Space dock look of a faction unit (`"tear:2"` etc.), or null for every other unit. */
export function dockLookOf(unit: FactionUnit | null | undefined): `${DockLook}:${1 | 2}` | null {
  const look = unit ? FACTION_DOCKS[unit.unitId as keyof typeof FACTION_DOCKS] : undefined;
  return look && unit ? `${look}:${unit.level}` : null;
}

/**
 * U1 faction cruisers (T-0144), keyed by the faction unit id (`assets/data/units/pok.json`,
 * `te_units.json`): Saturn Engine I/II (Titans) and the Corsair (Mentak, the flipped breakthrough
 * The Table's Grace). The Corsair is a single unit, a third cruiser level: its key has no version
 * (its `FactionUnit.level` depends on the data record and does not matter).
 */
export const FACTION_CRUISERS = {
  titans_cruiser: "se",
  mentak_cruiser3: "corsair",
} as const;

export type CruiserLookKey = "se:1" | "se:2" | "corsair";

/** Cruiser look of a faction unit (`"se:2"`, `"corsair"`), or null for every other unit. */
export function cruiserLookOf(unit: FactionUnit | null | undefined): CruiserLookKey | null {
  const look = unit ? FACTION_CRUISERS[unit.unitId as keyof typeof FACTION_CRUISERS] : undefined;
  if (!look || !unit) return null;
  return look === "corsair" ? "corsair" : `se:${unit.level}`;
}

/** The Hel-Titan (Titans PDS, both a structure and a ground force: `pok.json` `titans_pds`). */
export const HEL_TITAN = "titans_pds";

/** Hel-Titan look of a faction unit (`"ht:1"` / `"ht:2"`), or null for every other unit. */
export function titanLookOf(unit: FactionUnit | null | undefined): `ht:${1 | 2}` | null {
  return unit?.unitId === HEL_TITAN ? `ht:${unit.level}` : null;
}

/** The Sardakk N'orr Exotrireme (`assets/data/units/pok.json`; II = `sardakk_dreadnought2`, tech `exo2`). */
export const EXOTRIREME = "sardakk_dreadnought";

/** The Embers of Muaat Prototype War Sun (`pok.json`; II = `muaat_warsun2`, tech `pws2`). */
export const PROTOTYPE_WAR_SUN = "muaat_warsun";

/**
 * Exotrireme version of a faction unit (T-0145), or null. Mod copies with the same core id
 * (`miltymod_sardakk_dreadnought`) count too.
 */
export function exotriremeLevel(unit: FactionUnit | null | undefined): 1 | 2 | null {
  return unit?.unitId.endsWith(EXOTRIREME) ? unit.level : null;
}

/**
 * Prototype War Sun version of a faction unit (T-0145), or null. Mod copies with the same core id
 * (`miltymod_muaat_warsun`, `pi_muaat_warsun`) and the Twilight's Fall copy `tf-pws` count too;
 * a war sun without a faction (`baldrick_muaat_warsun`) never reaches here (`factionUnitOf`).
 */
export function protoWarSunLevel(unit: FactionUnit | null | undefined): 1 | 2 | null {
  if (!unit) return null;
  return unit.unitId.endsWith(PROTOTYPE_WAR_SUN) || unit.unitId === "tf-pws" ? unit.level : null;
}

/** The Federation of Sol Advanced Carrier (`assets/data/units/pok.json`; II = `sol_carrier2`, tech `ac2`). */
export const ADVANCED_CARRIER = "sol_carrier";

/** The Naalu Collective Hybrid Crystal Fighter (`pok.json`; II = `naalu_fighter2`, tech `hcf2`). */
export const HYBRID_CRYSTAL_FIGHTER = "naalu_fighter";

/**
 * Advanced Carrier version of a faction unit (T-0146), or null. Mod copies with the same core id
 * (`miltymod_sol_carrier`) count too; Black Spectrum / Absol II copies upgrade from `sol_carrier`
 * itself, so they resolve to it already.
 */
export function advancedCarrierLevel(unit: FactionUnit | null | undefined): 1 | 2 | null {
  return unit?.unitId.endsWith(ADVANCED_CARRIER) ? unit.level : null;
}

/**
 * Hybrid Crystal Fighter version of a faction unit (T-0146), or null (`miltymod_naalu_fighter`
 * counts too).
 */
export function crystalFighterLevel(unit: FactionUnit | null | undefined): 1 | 2 | null {
  return unit?.unitId.endsWith(HYBRID_CRYSTAL_FIGHTER) ? unit.level : null;
}

/** Super Dreadnought version of a faction unit, or null. */
export function superDreadnoughtLevel(unit: FactionUnit | null | undefined): 1 | 2 | null {
  return unit?.unitId === SUPER_DREADNOUGHT ? unit.level : null;
}
