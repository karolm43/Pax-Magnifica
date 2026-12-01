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
import type { HeroFxRecipe } from "./heroBoardFx";

export type SignatureTier = "A" | "B";

export type SignatureFx = {
  tier: SignatureTier;
  recipe: HeroFxRecipe;
};

/**
 * Faction signature effects by component id. The guard test compares this map with the table in
 * RULES.md 64.5 in both directions. Blocks F1a/F1b are in; F2-F5 add their factions here.
 */
export const SIGNATURE_FX: Record<string, SignatureFx> = {
  // Muaat - Star Forge (ACTION: 2 fighters or 1 destroyer in a system with a war sun). The war
  // sun's core swells white-hot, a molten ring spins out, and three ember trails carry chevrons
  // (the forged ships) away from it.
  "abilities:star_forge": {
    tier: "A",
    recipe: {
      dim: 0.22,
      target: "token",
      mark: "starforge",
      tone: "255 170 70",
      ms: 3000,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "warSunEnter", gain: 0.55, rate: 1.15 },
        { at: 500, name: "sunfire", gain: 0.45, rate: 1.2 },
        { at: 1900, name: "arrive", gain: 0.35, rate: 1.3 },
      ],
    },
  },
  // Sol - Orbital Drop (ACTION: 2 infantry on a planet you control). Two heavy capsules fall from
  // the sky, hit in a ring of dust, and two infantry chevrons stand up - unlike the Yin hero's
  // swarm of small clone pods.
  "abilities:orbital_drop": {
    tier: "A",
    recipe: {
      dim: 0.2,
      target: "token",
      mark: "orbitaldrop",
      tone: "255 205 90",
      ms: 2600,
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
      dim: 0.24,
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
  // Yin - Indoctrination (ground combat: one enemy infantry becomes Yin's). A white halo opens
  // over the rival infantry, rays of thought rise, and the chevron bleeds from enemy grey to Yin
  // white. Moyin's Ashes (the mech variant) plays the same mark - the halo becomes a mech.
  "abilities:indoctrination": {
    tier: "A",
    recipe: {
      dim: 0.22,
      target: "token",
      mark: "indoctrinate",
      tone: "235 235 245",
      ms: 2600,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "sustain", gain: 0.4, rate: 0.6 },
        { at: 900, name: "mechStep", gain: 0.35, rate: 0.9 },
      ],
    },
  },
  // Mahact - Edict (win a combat: a rival's command token joins the Mahact fleet pool). A crimson
  // gene helix reaches across the system, its ring turns, and a command chip is dragged out of it
  // towards the Mahact sheet.
  "abilities:edict": {
    tier: "A",
    recipe: {
      dim: 0.26,
      target: "token",
      mark: "edict",
      tone: "230 50 70",
      ms: 2800,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "warSunEnter", gain: 0.35, rate: 0.7 },
        { at: 900, name: "diceClack", gain: 0.4, rate: 0.5 },
        { at: 1500, name: "armorHit", gain: 0.4, rate: 0.9 },
      ],
    },
  },
  // Titans - Awaken (after activating a system with sleeper tokens, each becomes a PDS). The
  // dormant rune on the planet cracks, the ground heaves, and an armoured tower rises out of the
  // fissure in pink magma light.
  "abilities:awaken": {
    tier: "A",
    recipe: {
      dim: 0.24,
      target: "token",
      mark: "sleeper",
      tone: "255 110 170",
      ms: 3000,
      area: { self: true, kinds: ["gain"] },
      sounds: [
        { at: 0, name: "mechStep", gain: 0.5, rate: 0.55 },
        { at: 700, name: "explosionHeavy", gain: 0.45, rate: 0.55 },
        { at: 1600, name: "armorHit", gain: 0.4, rate: 0.7 },
      ],
    },
  },
};

/** The recipe for a component id, or `undefined` when that component has no animation. */
export function signatureRecipe(component: string): SignatureFx | undefined {
  return SIGNATURE_FX[component];
}
