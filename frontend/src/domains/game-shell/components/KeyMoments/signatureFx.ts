/**
 * Faction signature moments (RULES.md 64.5) - one recipe per PUBLIC component, keyed by the
 * component id the engine puts in an `ability_used` fact (`abilities:star_forge`,
 * `units:muaat_flagship`, `technologies:...`, `breakthroughs:...`, `leaders:<agent>`).
 *
 * Adding an animation = one entry here and one row in `docs/rules/R64.md` section 64.5;
 * `tests/test_signature_fx_guard.py` keeps the two in step. Hero ids are not here: a hero
 * has its own scene and board effect (`HERO_BOARD_FX`).
 *
 * Tiers (user decision 2026-12-01): `A` = a board effect with a light dim/sweep (ACTION and
 * rare components), `B` = a micro mark (no dim, at most ~1 s, never blocks the queue) for
 * anything that can fire most rounds. `short` in the settings plays A as B.
 */
import type { FxMark, HeroFxRecipe } from "./heroBoardFx";
import type { BattleFxRecipe } from "@/domains/battle/battleSignatureStore";
import type { SignatureGlyphName } from "@/shared/ui/SignatureMarks/SignatureMarks";

/**
 * A map signature drawn by a shared glyph whose name is not in `FxMark` yet (T-0147: `heroBoardFx.ts`
 * was locked by T-0133 then). `HeroFxMarks` sends every `SIGNATURE_GLYPHS` name to the glyph at run
 * time, so only the type is widened here. Fold the name into `FxMark` when that file is free.
 */
const glyphMark = (name: SignatureGlyphName): FxMark => name as FxMark;

/** Watcher on both surfaces: the wing's slow sweep, a muffled close over the card, the mech spent. */
const WATCHER_SOUNDS: HeroFxRecipe["sounds"] = [
  { at: 100, name: "retreat", gain: 0.25, rate: 0.6 },
  { at: 520, name: "armorHit", gain: 0.25, rate: 0.6 },
  { at: 760, name: "mechPowerDown", gain: 0.25, rate: 1.2 },
];

export type SignatureTier = "A" | "B";

/** A signature draws either on the map (`HeroFxRecipe`) or over the battle field (F2). */
export type CardFxRecipe = Pick<HeroFxRecipe, "ms" | "sounds" | "dim"> & {
  card: true;
  mark: "darkPact" | "bloodPact" | "telepathic" | "alliance" | "shard" | "obsidian" | "silver" | "returnFrame";
};
export type SignatureRecipe = HeroFxRecipe | BattleFxRecipe | CardFxRecipe;

export type SignatureFx = {
  tier: SignatureTier;
  /** The map recipe, or the only recipe when the signature always resolves in a battle. */
  recipe: SignatureRecipe;
  /**
   * A signature that can also resolve while the battle window is open (Watcher cancels a card
   * played in a combat): the stage uses this recipe then, and `recipe` on the map otherwise.
   */
  battle?: BattleFxRecipe;
  /**
   * Battle and invasion windows cover the map and card stage. Keep these signatures
   * aside until both windows close, without holding up effects inside the battle.
   */
  afterBattle?: boolean;
};

/** True for a recipe that belongs inside the battle window (KeyMomentStage routes it there). */
export function isBattleRecipe(recipe: SignatureRecipe): recipe is BattleFxRecipe {
  return "battle" in recipe;
}

/**
 * The recipe to draw for a signature: its in-battle variant when the battle window is open,
 * else its map recipe. Always-battle signatures have only a `battle` recipe.
 */
export function surfaceRecipe(
  fx: SignatureFx | undefined,
  battleOpen: boolean,
): SignatureRecipe | undefined {
  if (!fx) return undefined;
  return battleOpen && fx.battle ? fx.battle : fx.recipe;
}

/**
 * Faction signature effects by component id. The guard test compares this map with the table in
 * RULES.md 64.5 in both directions. Blocks F1a/F1b are in; F2-F5 add their factions here.
 */
export const SIGNATURE_FX: Record<string, SignatureFx> = {
  // Memoria's predictive flak pods (cardLore.ts:641). The receiving clock starts
  // before the emitting one. II peels back three nested layers of the same instant.
  "units:nomad_flagship": {
    tier: "A",
    recipe: { target: "token", area: { self: true, kinds: ["gain"] }, mark: "memoria", tone: "186 136 255", ms: 3100, dim: .39 },
  },
  "units:nomad_flagship2": {
    tier: "A",
    recipe: { target: "token", area: { self: true, kinds: ["gain"] }, mark: "memoriaII", tone: "255 117 206", ms: 3600, dim: .48 },
  },
  // cardLore.ts: the silent Empyrean handoff and the four votes rising in unison.
  "promissory_notes:dark_pact": { tier: "B", afterBattle: true, recipe: { card: true, mark: "darkPact", ms: 1200 } },
  "promissory_notes:blood_pact": { tier: "B", afterBattle: true, recipe: { card: true, mark: "bloodPact", ms: 1200 } },
  // telepathic / naalu0: a thought becomes the initiative seal on the strategy card.
  "abilities:telepathic": { tier: "B", afterBattle: true, recipe: { card: true, mark: "telepathic", ms: 1200 } },
  // yinbt: the brother inherits the other commander's ability, not their colour.
  "breakthroughs:yinbt": { tier: "A", afterBattle: true, recipe: { card: true, mark: "alliance", ms: 3300 } },
  // pok.json: the broken throne changes hands; the black blade takes a secret.
  "relics:shard": { tier: "A", afterBattle: true, recipe: { card: true, mark: "shard", ms: 2900 } },
  "relics:obsidian": { tier: "B", afterBattle: true, recipe: { card: true, mark: "obsidian", ms: 1200 } },
  // Shen're Ix Ianovar (cardLore.ts). The losing home hex is no longer on the map.
  "relics:thesilverflame": { tier: "A", afterBattle: true, recipe: { card: true, mark: "silver", ms: 3400 } },
  // cardLore.ts keleresbt: a ring of sensor spires rises over Imperial Intelligence.
  "breakthroughs:keleresbt": {
    tier: "A",
    recipe: { target: "token", area: { self: true, kinds: ["gain"] }, mark: glyphMark("vigilia"), tone: "123 214 255", dim: .3, ms: 3300 },
  },
  // Both of Il Na Viroset's tokens leave the reactivated system (mahact.py:810).
  "leaders:mahactcommander": {
    tier: "B",
    recipe: { target: "token", area: { self: true, kinds: ["gain"] }, mark: glyphMark("recall"), tone: "255 194 82", ms: 1200 },
  },
  // Lazax Gate Folding's exhaust note is the infantry placement, not a wormhole opening.
  "technologies:lgf": {
    tier: "A",
    recipe: { target: "token", area: { self: true, kinds: ["gain"] }, mark: glyphMark("lazax"), tone: "213 160 255", ms: 2600, dim: .22 },
  },
  // Absolute Synergy and the end-of-combat flip (cardLore.ts naaz_voltron / naaz_mech_space).
  "breakthroughs:naazbt": {
    tier: "A",
    recipe: { target: "token", area: { self: true, kinds: ["gain"] }, mark: glyphMark("maximum"), tone: "102 255 176", ms: 3200, dim: .34 },
  },
  "units:naaz_mech_space": {
    tier: "B",
    recipe: { target: "token", area: { self: true, kinds: ["gain"] }, mark: glyphMark("touchdown"), tone: "98 228 255", ms: 1200 },
    battle: { battle: { anchor: "self" }, mark: "touchdown", tone: "98 228 255", ms: 1200 },
  },
  // cardLore.ts letnevbt: Farran brings the chosen prow into a moon's well.
  "breakthroughs:letnevbt": {
    tier: "B",
    recipe: { battle: { anchor: "self" }, mark: "gravleash", tone: "255 98 68", ms: 1200 },
  },
  // cardLore.ts muaatbt: plasma condenses. Only the destination is public on a move.
  "breakthroughs:muaatbt": {
    tier: "A",
    recipe: {
      target: "token", mark: "avernus", tone: "255 143 58", ms: 4000, dim: 0.42,
      area: { self: true, kinds: ["gain"] },
    },
  },
  // cardLore.ts terraform: water breaks through terraces raised by Titan engines.
  "promissory_notes:terraform": {
    tier: "A",
    recipe: {
      target: "token", mark: "terraces", tone: "97 250 210", ms: 4100, dim: 0.36,
      area: { self: true, kinds: ["gain"] },
    },
  },
  // cardLore.ts mahact_mech: the staff revokes the activator's command.
  "units:mahact_mech": {
    tier: "A",
    recipe: {
      target: "token", mark: "starlancer", tone: "255 189 80", ms: 2400, dim: 0.2,
      area: { self: true, kinds: ["gain"] },
    },
  },
  // Yin Devotion: the chosen hull rams a rival. A hit does not imply a kill.
  "abilities:devotion": {
    tier: "B",
    recipe: { battle: { anchor: "foe" }, mark: "devotion", tone: "255 200 94", ms: 1200 },
  },
  // Muaat - Star Forge (ACTION: 2 fighters or 1 destroyer in a system with a war sun). The war
  // sun's core swells white-hot, a molten ring spins out, and ember trails carry the forged ships
  // (real sprites) away from it.
  "abilities:star_forge": {
    tier: "A",
    recipe: {
      dim: 0.22,
      target: "token",
      mark: "starforge",
      tone: "255 170 70",
      ms: 2800,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "warSunEnter", gain: 0.55, rate: 1.15 },
        { at: 500, name: "sunfire", gain: 0.45, rate: 1.2 },
        { at: 1900, name: "arrive", gain: 0.35, rate: 1.3 },
      ],
    },
  },
  // Sol - Orbital Drop (ACTION: 2 infantry on a planet you control). Two heavy capsules fall from
  // the sky, hit in a ring of dust, and two infantry in the player's colour stand up - unlike the
  // Yin hero's small violet pods.
  "abilities:orbital_drop": {
    tier: "A",
    recipe: {
      dim: 0.22,
      target: "token",
      mark: "orbitaldrop",
      tone: "255 205 90",
      ms: 2800,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 150, name: "dropPod", gain: 0.55, rate: 1.1 },
        { at: 420, name: "dropPod", gain: 0.45, rate: 0.9 },
        { at: 1000, name: "podLand", gain: 0.6 },
        { at: 1140, name: "podLand", gain: 0.5, rate: 0.9 },
      ],
    },
  },
  // L1Z1X - Assimilate (take a planet: every rival PDS / space dock becomes yours). Red circuit
  // paths crawl over the planet, the image tears into glitch bands, then a scan ring flips the
  // tile into the Mindnet colour.
  "abilities:assimilate": {
    tier: "A",
    recipe: {
      dim: 0.22,
      target: "token",
      mark: "assimilate",
      tone: "235 45 45",
      ms: 2800,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "plasma", gain: 0.3, rate: 1.6 },
        { at: 600, name: "laser", gain: 0.25, rate: 2.4 },
        { at: 900, name: "laser", gain: 0.25, rate: 2.8 },
        { at: 1600, name: "armorHit", gain: 0.45, rate: 1.6 },
      ],
    },
  },
  // Yin - Indoctrination (ground combat: one enemy infantry becomes Yin's). The genetic spinner loom
  // (Brother Omar, cardLore.ts) winds its thread round the rival soldier, the thread closes into the
  // egg of the Brotherhood's emblem, and the egg cracks open with the Yin unit in it - the infantry,
  // or the mech of Moyin's Ashes. Played INSIDE the battle window (RULES.md 64.5, block F2): it
  // resolves at the start of a ground combat, when the window covers the map. The violet, the pink rim
  // and the small golden core are the emblem (assets/factions/yin.png), as quiet as the Yin hero.
  // Sound: the loom whirls, the egg closes, the shell opens.
  "abilities:indoctrination": {
    tier: "A",
    recipe: {
      battle: { anchor: "foe" },
      dim: 0.18,
      mark: "indoctrinate",
      tone: "178 92 220",
      ms: 2800,
      sounds: [
        { at: 200, name: "warSunEnter", gain: 0.2, rate: 1.7 },
        { at: 1050, name: "podLand", gain: 0.26, rate: 1.4 },
        { at: 1580, name: "mechPowerDown", gain: 0.2, rate: 1.5 },
      ],
    },
  },
  // Edict (mahact.py:222): the rival's command token is seized by crimson
  // pincers and forced into the Mahact fleet pool when the battle is won.
  "abilities:edict": {
    tier: "A",
    recipe: {
      battle: { anchor: "foe" },
      dim: 0.22,
      mark: "edict",
      tone: "230 50 70",
      ms: 2800,
      sounds: [
        { at: 0, name: "warSunEnter", gain: 0.35, rate: 0.7 },
        { at: 900, name: "diceClack", gain: 0.4, rate: 0.5 },
        { at: 1500, name: "armorHit", gain: 0.4, rate: 0.9 },
      ],
    },
  },
  // Titans - Awaken (after activating a system with sleeper tokens, each becomes a PDS). The
  // dormant rune on the planet cracks, the ground heaves, and the PDS rises out of the fissure in
  // pink magma light.
  "abilities:awaken": {
    tier: "A",
    recipe: {
      dim: 0.22,
      target: "token",
      mark: "sleeper",
      tone: "255 110 170",
      ms: 2800,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "mechStep", gain: 0.5, rate: 0.55 },
        { at: 700, name: "explosionHeavy", gain: 0.45, rate: 0.55 },
        { at: 1600, name: "armorHit", gain: 0.4, rate: 0.7 },
      ],
    },
  },
  // Mentak - Ambush (start of a space combat: up to 2 cruisers/destroyers roll before the first
  // round). Played INSIDE the battle window (block F2): cruisers decloak out of an asteroid
  // shadow at the screen edge and fire first.
  "abilities:ambush": {
    tier: "A",
    recipe: {
      battle: { anchor: "self" },
      dim: 0.22,
      mark: "ambush",
      tone: "255 140 60",
      ms: 2800,
      sounds: [
        { at: 0, name: "mechPowerDown", gain: 0.4, rate: 0.55, reverse: true },
        { at: 380, name: "fleetEnter", gain: 0.4, rate: 1.4 },
        { at: 640, name: "laser", gain: 0.45, rate: 1.3 },
        { at: 760, name: "laser", gain: 0.4, rate: 1.5 },
        { at: 900, name: "impact", gain: 0.4, rate: 1.1 },
      ],
    },
  },
  // Letnev - Munitions Reserves (spend 2 TG at the start of a combat round to re-roll dice). Tier
  // B (T-0136; source: `cardLore.ts` "munitions", "double the plasma charge"): two trade goods
  // press into two shells that slide into the breech and settle. The dice re-roll on the stage.
  "abilities:munitions": {
    tier: "B",
    recipe: {
      battle: { anchor: "self" },
      mark: "munitions",
      tone: "255 190 90",
      ms: 1200,
      sounds: [
        { at: 20, name: "diceClack", gain: 0.4, rate: 0.9 },
        { at: 300, name: "diceClack", gain: 0.35, rate: 0.75 },
        { at: 760, name: "armorHit", gain: 0.35, rate: 0.7 },
      ],
    },
  },
  // Sardakk N'orr - Exotrireme II (after a combat round: destroy this unit to destroy up to 2
  // ships). The Exotrireme rams - claws rake the enemy ships and they crumple.
  "technologies:exo2": {
    tier: "A",
    recipe: {
      battle: { anchor: "foe" },
      dim: 0.22,
      mark: "exotrireme",
      tone: "255 60 50",
      ms: 2800,
      sounds: [
        { at: 0, name: "warSunEnter", gain: 0.3, rate: 1.5 },
        { at: 520, name: "armorHit", gain: 0.45, rate: 0.9 },
        { at: 640, name: "armorHit", gain: 0.4, rate: 1.0 },
        { at: 900, name: "explosion", gain: 0.5, rate: 0.8 },
        { at: 1120, name: "explosionHeavy", gain: 0.45, rate: 0.7 },
      ],
    },
  },
  // Jol-Nar - J.N.S. Hylarim (each natural 9/10 on this ship's combat roll produces 2 extra
  // hits). Tier B (T-0136; source: `cardLore.ts` "jolnar_flagship", reactor draw routed into the
  // experimental arrays): the die burns on the flagship's hull, the bow dish discharges one lance
  // from the hull that splits into three prongs.
  "units:jolnar_flagship": {
    tier: "B",
    recipe: {
      battle: { anchor: "self" },
      mark: "hylarim",
      tone: "90 180 255",
      ms: 1200,
      sounds: [
        { at: 60, name: "diceClack", gain: 0.35, rate: 1 },
        { at: 160, name: "sustain", gain: 0.3, rate: 1.2 },
        { at: 540, name: "laser", gain: 0.3, rate: 1.4 },
        { at: 660, name: "laser", gain: 0.22, rate: 1.7 },
      ],
    },
  },
  // Nekro - Technological Singularity (once per combat, after an opponent's unit is destroyed:
  // gain 1 technology they own). Tier B on the opponent's side: the wreck dissolves into a red
  // data stream and a technology chip glitches into existence over it.
  "abilities:technological_singularity": {
    tier: "B",
    recipe: {
      battle: { anchor: "foe" },
      mark: "singularity",
      tone: "235 30 45",
      ms: 1200,
      sounds: [
        { at: 0, name: "mechPowerDown", gain: 0.35, rate: 1.35 },
        { at: 480, name: "sustain", gain: 0.3, rate: 2.1 },
        { at: 880, name: "diceClack", gain: 0.3, rate: 2.3 },
      ],
    },
  },
  // Cabal - Devour (capture destroyed units). Tier B: a red maw opens instead of the explosion
  // and drags the destroyed ship in.
  "abilities:devour": {
    tier: "B",
    recipe: {
      battle: { anchor: "foe" },
      mark: "devourmaw",
      tone: "200 30 70",
      ms: 1200,
      sounds: [
        { at: 0, name: "plasma", gain: 0.3, rate: 0.5 },
        { at: 260, name: "explosionHeavy", gain: 0.3, rate: 0.5, reverse: true, endIn: 800 },
        { at: 860, name: "arriveHeavy", gain: 0.25, rate: 0.6 },
      ],
    },
  },
  // Cabal - Vortex (ACTION: exhaust to capture 1 unit of a rival's unit type from their reinforcements,
  // choosing a unit next to a Cabal space dock). Tier A over the chosen unit's system (the note's
  // position): the maw opens, a gravity shear snaps out and reels a ghost of that unit in - the
  // board piece stays (source: `cardLore.ts` "vtx"; T-0147). Red from `assets/factions/cabal.png`.
  "technologies:vtx": {
    tier: "A",
    recipe: {
      dim: 0.22,
      target: "token",
      mark: glyphMark("vortex"),
      tone: "200 30 70",
      ms: 2800,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "warSunEnter", gain: 0.3, rate: 0.55 },
        { at: 560, name: "laser", gain: 0.3, rate: 0.7 },
        { at: 1250, name: "explosionHeavy", gain: 0.3, rate: 0.5, reverse: true, endIn: 900 },
        { at: 2250, name: "arriveHeavy", gain: 0.25, rate: 0.6 },
      ],
    },
  },
  // Nomad - The Thundarian (agent: rewind the combat round, any combat). Tier A over the whole
  // field: time ripples inward, the dice fly back up and the round counter unwinds.
  "leaders:nomadagentthundarian": {
    tier: "A",
    recipe: {
      battle: { anchor: "center" },
      dim: 0.22,
      mark: "rewind",
      tone: "110 225 255",
      ms: 2800,
      sounds: [
        { at: 0, name: "mechPowerDown", gain: 0.4, rate: 0.9, reverse: true },
        { at: 480, name: "diceThrow", gain: 0.4, rate: 0.8, reverse: true },
        { at: 1500, name: "diceClack", gain: 0.35, rate: 1.25 },
      ],
    },
  },
  // Argent - Raid Formation (excess AFB hits damage ships with SUSTAIN DAMAGE). Tier B on the
  // target's side: the salvo strafes in a V-formation and the spill-over cracks armour.
  "abilities:raid_formation": {
    tier: "B",
    recipe: {
      battle: { anchor: "foe" },
      mark: "raid",
      tone: "255 150 60",
      ms: 1200,
      sounds: [
        { at: 0, name: "flak", gain: 0.4, rate: 1.2 },
        { at: 280, name: "flak", gain: 0.35, rate: 1.4 },
        { at: 640, name: "armorHit", gain: 0.35, rate: 1.1 },
      ],
    },
  },
  // Naalu - Foresight (another player moves into a system with only your ships: they slip to an
  // adjacent one). The note names the DESTINATION system; the ships slip in there, violet
  // after-images blink out behind them and the strategy token clicks into place.
  "abilities:foresight": {
    tier: "A",
    recipe: {
      dim: 0.22,
      target: "token",
      mark: "foresight",
      tone: "185 120 255",
      ms: 2800,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "mechPowerDown", gain: 0.35, rate: 1.5, reverse: true },
        { at: 480, name: "sustain", gain: 0.3, rate: 1.4 },
        { at: 1100, name: "diceClack", gain: 0.45, rate: 0.8 },
      ],
    },
  },
  // Arborec - Mitosis (status phase: 1 infantry on a controlled planet). Tier B: a spore puff,
  // a vine curls up and an infantry sprouts where the note points.
  "abilities:mitosis": {
    tier: "B",
    recipe: {
      target: "token",
      mark: "mitosis",
      tone: "120 230 110",
      ms: 1200,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "plasma", gain: 0.25, rate: 1.8 },
        { at: 200, name: "podLand", gain: 0.3, rate: 1.4 },
        { at: 700, name: "mechStep", gain: 0.25, rate: 1.6 },
      ],
    },
  },
  // Winnu - Reclamation (after gaining Mecatol Rex: 1 PDS and 1 space dock there). Tier A: the
  // golden imperial sigil stamps the planet and the structures rise under a crown halo.
  "abilities:reclamation": {
    tier: "A",
    recipe: {
      dim: 0.22,
      target: "token",
      mark: "reclamation",
      tone: "255 210 90",
      ms: 2800,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "arriveHeavy", gain: 0.45, rate: 1.1 },
        { at: 480, name: "sustain", gain: 0.3, rate: 1.2 },
        { at: 1100, name: "mechStep", gain: 0.4, rate: 0.8 },
        { at: 1700, name: "armorHit", gain: 0.35, rate: 0.9 },
      ],
    },
  },
  // Saar - Deorbit Barrage (breakthrough ACTION: spend resources to bombard a planet near an
  // asteroid field). Tier A: chunks break off the field, arc across and rain onto the planet.
  "breakthroughs:saarbt": {
    tier: "A",
    recipe: {
      dim: 0.22,
      target: "token",
      mark: "deorbit",
      tone: "230 150 60",
      ms: 2800,
      quake: [{ at: 1700, px: 4, ms: 420 }],
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "missile", gain: 0.45, rate: 0.8 },
        { at: 1600, name: "groundBlast", gain: 0.6, rate: 0.9 },
        { at: 1740, name: "explosionHeavy", gain: 0.5, rate: 0.75 },
        { at: 2100, name: "impact", gain: 0.35, rate: 0.7 },
      ],
    },
  },
  // Creuss - Dimensional Splicer (start of a space combat in a wormhole system: 1 hit). Tier B in
  // the battle window, on the opponent's side: a wormhole tear opens and spits the hit across.
  "technologies:ds": {
    tier: "B",
    recipe: {
      battle: { anchor: "foe" },
      mark: "splicer",
      tone: "110 190 255",
      ms: 1200,
      sounds: [
        { at: 0, name: "warSunEnter", gain: 0.3, rate: 0.6 },
        { at: 420, name: "laser", gain: 0.4, rate: 1.5 },
        { at: 620, name: "armorHit", gain: 0.4, rate: 1.1 },
      ],
    },
  },
  // Naaz-Rokha - Eidolon (a mech in the active system's space area at the start of a space combat
  // flips to Z-Grav Eidolon). Tier B in the battle window: the mech folds into its space form.
  "units:naaz_mech": {
    tier: "B",
    recipe: {
      battle: { anchor: "self" },
      mark: "eidolon",
      tone: "110 220 160",
      ms: 1200,
      sounds: [
        { at: 0, name: "mechPowerDown", gain: 0.35, rate: 1.2 },
        { at: 500, name: "fleetEnter", gain: 0.3, rate: 1.6 },
      ],
    },
  },
  // Hacan - Production Biomes (ACTION: 4 trade goods, 2 for another player). Tier A over the
  // Hacan home: golden stalks grow and coins fountain up.
  "technologies:pm": {
    tier: "A",
    recipe: {
      dim: 0.22,
      target: "token",
      mark: "biomes",
      tone: "255 200 70",
      ms: 2800,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 200, name: "sustain", gain: 0.3, rate: 1.3 },
        { at: 700, name: "diceThrow", gain: 0.45, rate: 1.4 },
        { at: 1200, name: "diceClack", gain: 0.35, rate: 1.6 },
      ],
    },
  },
  // Xxcha - Peace Accords (after Diplomacy: annex an empty planet next to yours). Tier A over the
  // planet: two halves of a Xxcha shell rim close slowly round it, then garden fronds unfurl from
  // under the shell (T-0134; `factions/base.json:938`, `factionLore.ts:1391`, `:1423`).
  "abilities:peace_accords": {
    tier: "A",
    recipe: {
      dim: 0.22,
      target: "token",
      mark: "peace",
      tone: "110 230 190",
      ms: 2800,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "sustain", gain: 0.3, rate: 0.7 },
        // The two halves of the shell meet (beat 5 of 12).
        { at: 1170, name: "armorHit", gain: 0.3, rate: 0.55 },
        { at: 1400, name: "sustain", gain: 0.25, rate: 1 },
      ],
    },
  },
  // Keleres - Artemiris (another player activates its system: 2 influence). Tier B: the Tribunii
  // seal flashes on the system and two influence chips fly away to the Keleres.
  "units:keleres_flagship": {
    tier: "B",
    recipe: {
      target: "token",
      mark: "toll",
      tone: "120 215 255",
      ms: 1200,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "sustain", gain: 0.3, rate: 1.4 },
        { at: 500, name: "diceClack", gain: 0.35, rate: 2 },
        { at: 600, name: "diceClack", gain: 0.3, rate: 2.2 },
      ],
    },
  },
  // Firmament - a plot placed (Plots Within Plots). Tier B over the pinned rival's home: a
  // face-down card slides in under a shadow and their control token is pinned on it. Which plot
  // never shows (RULES.md 64.1).
  "abilities:plotsplots": {
    tier: "B",
    recipe: {
      target: "token",
      mark: "plot",
      tone: "120 132 255",
      ms: 1200,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "retreat", gain: 0.25, rate: 0.6 },
        { at: 650, name: "diceClack", gain: 0.4, rate: 0.6 },
      ],
    },
  },
  // Empyrean - Watcher (remove the mech to cancel a rival's action card, units/pok.json:232). Tier
  // B: the played card stands face up, the mech's black leathery wing closes over it slowly and the
  // card crumbles to dust; the wing and the spent mech dissolve. No eye - the Empyrean are faceless
  // and black-winged (factionLore.ts:695, :715; T-0043). Sounds: a low hush, a muffled close.
  "units:empyrean_mech": {
    tier: "B",
    recipe: {
      target: "token",
      mark: "watcher",
      tone: "170 110 255",
      ms: 1200,
      area: { self: true, kinds: ["gain"] },
      sounds: WATCHER_SOUNDS,
    },
    // Watcher may answer a card played in a combat, while the battle window covers the map
    // (T-0064): the same glyph over the Empyrean's own panel, map mark otherwise.
    battle: {
      battle: { anchor: "self" },
      mark: "watcher",
      tone: "170 110 255",
      ms: 1200,
      sounds: WATCHER_SOUNDS,
    },
  },
  // Last Bastion - Liberate (gaining a planet: ready it, or place 1 infantry). Tier B: a rally
  // flag is planted and an infantry drops in.
  "abilities:liberate": {
    tier: "B",
    recipe: {
      target: "token",
      mark: "liberate",
      tone: "255 196 84",
      ms: 1200,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 60, name: "mechStep", gain: 0.3, rate: 1.3 },
        { at: 420, name: "dropPod", gain: 0.3, rate: 1.3 },
        { at: 640, name: "podLand", gain: 0.3, rate: 1.2 },
      ],
    },
  },
  // Deepwrought and Crimson keep their other moments: Visionaria Select (Deepwrought) and
  // Subatomic Splicer (Crimson) were puns or stock icons and are gone (T-0043 drop verdict).
  // Yssaril - Mageon Implants (ACTION: look at a rival's action cards and take 1). Tier B over the
  // victim's home: the rival's hand slides FACE-DOWN out of a pool of shadow, one card peels away
  // and the rest sink back (T-0134; `cardLore.ts:367`) - which card never shows (RULES.md 64.1).
  "technologies:mi": {
    tier: "B",
    recipe: {
      target: "token",
      mark: "mageon",
      tone: "120 235 150",
      ms: 1200,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 80, name: "diceClack", gain: 0.2, rate: 0.7 },
        // The taken card peels away (beat 4.6 of 12).
        { at: 460, name: "retreat", gain: 0.25, rate: 1.4 },
      ],
    },
  },
};

/**
 * Prototype War Sun II (PAX, `units/black_spectrum.json:193`): the active effect that treats a
 * flagship system as a supernova for the rest of the action (`map_anomalies.SUPERNOVA_EFFECT`).
 * The engine writes no `ability_used` note for it; the public Activity fact `supernova` (player,
 * position) starts the moment instead (`keyMoments.ts` supernovaMoments, T-0213).
 */
export const PWS2_SUPERNOVA = "units:muaat_warsun2:supernova";

/**
 * Signatures started by a dedicated public fact instead of an `ability_used` note. Kept apart
 * from `SIGNATURE_FX`, whose keys mirror the component table of RULES.md 64.5.
 */
export const FACT_SIGNATURE_FX: Record<string, SignatureFx> = {
  // Muaat - Prototype War Sun II: "assign a hit to this unit to treat 1 system ... that contains your
  // flagship as if it were a supernova for the duration of that action" (card text above). Source of
  // the motif: `cardLore.ts` pws2 "its containment core burning brighter and faster". The war sun's
  // white-hot core flares, its containment ring breaks into four arcs that drift apart, two short
  // plumes vent with ash, and the flagship's system settles into a dim ember glow like a small star -
  // the look it keeps for the rest of the action. Drawn by the tile itself under its units
  // (`Pws2SupernovaOverlay`); the `warsunnova` mark of the FX layer is empty. No implosion, no flash,
  // no shell and no ejecta: that is the hero's Nova Seed, which destroys the system for good. Tier A
  // (rare, once per hit); it waits for the battle window to close (`afterBattle`).
  // Sound: the hit on the hull, the core venting, a low ignition and its rumble.
  [PWS2_SUPERNOVA]: {
    tier: "A",
    afterBattle: true,
    recipe: {
      // Lighter than the usual 0.22: the dim lies over the whole board, units included, and would
      // damp the light the tile adds; the tile darkens its own art around the core instead.
      dim: 0.12,
      target: "token",
      mark: "warsunnova",
      tone: "255 150 60",
      ms: 2800,
      quake: [{ at: 1250, px: 2, ms: 520 }],
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "armorHit", gain: 0.35, rate: 0.55 },
        { at: 420, name: "mechPowerDown", gain: 0.3, rate: 0.5, reverse: true },
        { at: 1150, name: "sunfire", gain: 0.4, rate: 0.6 },
        { at: 1250, name: "explosionHeavy", gain: 0.35, rate: 0.45 },
      ],
    },
  },
};

export const MAXIMUM_RETURN: SignatureFx = { tier: "B", afterBattle: true, recipe: { card: true, mark: "returnFrame", ms: 1200 } };
export const MAXIMUM_REPAIR: SignatureFx = {
  tier: "B", recipe: { battle: { anchor: "self" }, mark: "refit", tone: "117 255 185", ms: 1200 },
};

/** The recipe for a component id, or `undefined` when that component has no animation. */
export function signatureRecipe(component: string, detail?: string | null): SignatureFx | undefined {
  if (component === "breakthroughs:naazbt" && detail === "Eidolon Maximum repaired") return MAXIMUM_REPAIR;
  if (component === "breakthroughs:naazbt" && detail?.startsWith("Eidolon Maximum gone")) return MAXIMUM_RETURN;
  return SIGNATURE_FX[component] ?? FACT_SIGNATURE_FX[component];
}
