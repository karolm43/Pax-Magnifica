/**
 * Heroes that resolve INSIDE a combat (T-0162). The battle window is opaque and covers the map,
 * so while it is open `KeyMomentStage` plays these recipes over the battle field
 * (`battle/BattleSignatureFx`) instead of the hero's map recipe in `HERO_BOARD_FX`. One glyph,
 * two surfaces: the map recipe and the battle recipe of a hero draw the same shared glyph
 * (`shared/ui/SignatureMarks`).
 *
 * Kept out of `heroBoardFx.ts` so the hero map table stays a map table.
 */
import type { BattleFxRecipe } from "@/domains/battle/battleSignatureStore";
import type { SignatureUnits } from "./keyMoments";

export const HERO_BATTLE_FX: Record<string, BattleFxRecipe> = {
  // Lyra Keen - Entity 4X41A "Apollo" (fires when a galvanized unit is destroyed, usually in a
  // combat): on the opponent's panel the two Seraphs rise at its near edge and lance every rival
  // piece the dice destroyed (the note's `lost`, victim's colour). Same glyph as the map.
  // 12 beats over 4.8 s = 400 ms a beat: lances from 1440 ms, the first break at 1680 ms.
  bastionhero: {
    battle: { anchor: "foe" },
    dim: 0.4,
    mark: "seraphs",
    tone: "255 196 84",
    ms: 4800,
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.45, rate: 0.6 },
      { at: 1000, name: "diceClack", gain: 0.35, rate: 1.4 },
      { at: 1440, name: "laser", gain: 0.4, rate: 1.1 },
      { at: 1680, name: "explosionHeavy", gain: 0.55, rate: 0.65 },
      { at: 1800, name: "laser", gain: 0.4, rate: 1.2 },
      { at: 3400, name: "warSunEnter", gain: 0.25, rate: 0.45 },
    ],
  },
  // Ipswitch, Loose Cannon - Sleeper Cell (at the start of a space combat): over the Mentak
  // panel chains pay out towards the enemy and clamp on; each ship really taken (the note's
  // `lost`) is hauled back as plates and welded into a Mentak ship of that type. At combat start
  // none is taken yet: the empty berth between the chains is the claim. Every placement batch
  // writes its own note afterwards (`_place_sleepers`, T-0172), so the weld plays with one plate
  // set per ship the engine put in the system.
  mentakhero: {
    battle: { anchor: "self" },
    dim: 0.3,
    mark: "salvage",
    tone: "255 140 60",
    ms: 4800,
    sounds: [
      { at: 0, name: "mechPowerDown", gain: 0.35, rate: 0.7, reverse: true },
      { at: 250, name: "diceClack", gain: 0.25, rate: 0.7 },
      { at: 550, name: "diceClack", gain: 0.25, rate: 0.75 },
      { at: 850, name: "diceClack", gain: 0.25, rate: 0.7 },
      { at: 1200, name: "armorHit", gain: 0.45, rate: 0.6 },
      // The first weld: beat 7.5 of 12 (400 ms a beat).
      { at: 3000, name: "plasma", gain: 0.3, rate: 0.7 },
    ],
  },
};

/** The hero's recipe for the surface in view: the battle one while the battle window is open. */
export function heroBattleRecipe(heroId: string, battleOpen: boolean): BattleFxRecipe | undefined {
  return battleOpen ? HERO_BATTLE_FX[heroId] : undefined;
}

/**
 * The pieces a battle hero took (`lost`), as the map mark's `units`: the map run has no field of
 * its own for taken pieces, so they travel as `units` and the glyph decides whose colour they
 * wear (the same way as Vortex, `signatureMapUnits`). Other heroes keep their own data.
 */
export function heroMapUnits(
  heroId: string,
  lost: Record<string, number> | null | undefined,
): SignatureUnits[] | undefined {
  if (!(heroId in HERO_BATTLE_FX) || !lost) return undefined;
  return [{ planet: null, units: lost }];
}
