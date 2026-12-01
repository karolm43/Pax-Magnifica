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
 * Faction signature effects by component id. Empty until the faction blocks land (F1-F5);
 * the guard test compares this map with the table in RULES.md 64.5 in both directions.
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
};

/** The recipe for a component id, or `undefined` when that component has no animation. */
export function signatureRecipe(component: string): SignatureFx | undefined {
  return SIGNATURE_FX[component];
}
