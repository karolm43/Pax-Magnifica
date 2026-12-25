/**
 * Efekty bohaterów NA PLANSZY (RULES.md 64.4) — po scenie bohatera mapa „reaguje” na jego
 * zdolność. Dane (który bohater -> jaki przepis) + czyste wyliczenie celów z kafelków mapy.
 * Rysuje `HeroBoardFxLayer` (warstwa w treści mapy, więc idzie za przesuwaniem i zoomem).
 * Nowy bohater w silniku => dopisz przepis tutaj (inaczej zostaje sama scena). Każdy bohater
 * ma WŁASNY znacznik pasujący do frakcji i zdolności — nie generyczny pierścień.
 */
import { create } from "zustand";
import type { Tile } from "@/entities/game/types";
import { getPlanetsByTileId } from "@/entities/lookup/planets";
import type { SoundName, SoundOpts } from "@/domains/battle/battleSound";
import type { CrimsonFx, HeroArea, ObsidianFx, RalNelFx, ReplacedTile, SignatureUnits } from "./keyMoments";
import { PWS2_SUPERNOVA } from "./signatureFx";

/** Gdzie na planszy dzieje się efekt. */
export type FxTarget =
  | "ground" // systemy z siłami naziemnymi bohatera
  | "defense" // systemy z PDS albo mechami bohatera (obrona planet)
  | "ships" // systemy ze statkami bohatera
  | "units" // systemy z dowolnymi jednostkami bohatera
  | "active" // aktywny system (produkcja / walka / inwazja), inaczej „units”
  | "mecatol" // Mecatol Rex
  | "home" // the owner's home system (one; without it on the board: the first system with its units)
  | "nova" // kafel supernowej Muaat (Nova Seed) — po wymianie kafla
  | "docks" // systemy z dokami bohatera (Dimensional Tear Cabal, przekaźnik Saar)
  | "planet" // system planety, do której bohater dołączył kartę (Geoform -> Elysium)
  | "destroyed" // system planety zniszczonej przez Stellar Converter (`tile.destroyedPlanets`)
  | "swapped" // both systems whose tiles swapped places (Singularity Reactor, `run.replaced`)
  | "token" // system where a Creuss wormhole token opened (`area` "gain" of the moment)
  | "border"; // both systems of a Void Tether border (`area` "gain" of the moment, RULES.md 62.20)

/** Wygląd efektu w systemie docelowym (każdy bohater ma własny, pasujący do frakcji). */
export type FxMark =
  | EncoreMark
  | "memoria" | "memoriaII"
  | "avernus"
  | "terraces"
  | "starlancer"
  | "bloom" // Arborec: pnącza i zarodniki
  | "beam" // Sol: orbitalne słupy światła
  | "coins" // Hacan: deszcz trade goods
  | "slash" // Sardakk N'orr: szpony
  | "crown" // Winnu: korona imperium i promienie
  | "forge" // Naaz-Rokha: kuźnia reliktu
  | "carapace" // Xxcha (Xxekir Grom): a shell grows over each planet, one growth ring per unit placed
  | "nova" // Muaat: supernowa
  | "legion" // Letnev (Darktalon Treilla): rank after rank of ship shadows fills the system
  | "labtank" // Jol-Nar (Rin): a laboratory tank, each swapped technology card sinks and its replacement settles
  | "salvage" // Mentak (Ipswitch): chains haul a wreck's plates across, welded into a Mentak ship (shared glyph)
  | "flock" // Argent Flight (Mirik Aun Sissiri): the moved ships swirl as one flock and settle on the command token
  | "drop" // Yin: amber gestation pods crack open, identical brothers step out
  | "warp" // L1Z1X: wyjście z ciemnej przestrzeni (siatka materializacji)
  | "relay" // Saar (Gurno Aggero): a dock relay fires, a ring of vitrified rock spreads
  | "psi" // Naalu: fale psioniczne i oko
  | "maw" // Cabal: wir Event Horizon wciągający sąsiednie systemy
  | "awaken" // Titans: przebudzenie Elysium
  | "converter" // Stellar Converter: okręty z BOMBARDMENT rozbijają planetę
  | "rift" // Creuss: two wormhole vortices joined by a tether, the tiles fly to trade places
  | "portal" // Creuss wormhole token: a vortex opens (and the old one collapses when moved)
  | "voidwing" // Empyrean (Procyon): frontier tokens settle in the void mist, a leathery wing folds over each one it explores
  | "tether" // Empyrean Void Tether: a dark seam seals the border, the two systems recoil
  | "timewarp" // Nomad: a chronometer rewinds over the flagship, chrono-locks open on its tokens
  | "keyhole" // Yssaril: shadows creep over rival homes, a keyhole is slashed open, a card is lifted
  | "benediction" // Mahact: a gene-sigil seizes a fleet, a chain drags it, binding links lock the combat
  | "devour" // Nekro: a viral lattice infects the system, tendrils drain the planet, a tech core is extracted
  | "overwing" // Keleres (Kuuasi): a Tribunii seal opens, a wing of chevrons dives in, arrival shockwaves
  | "covenant" // Keleres (Harka): a ring of cards fans out, three golden cards rise, the rest dissolve
  | "archon" // Keleres (Odlynn): a senate of vote pillars rises over Mecatol, the council seal slams down
  | "wavefunction" // Deepwrought: interfering waves collapse a technology card into shards
  | "tide" // Deepwrought (Oceanbound): water ripples where coexistence begins
  | "dive" // Deepwrought (Eanautic): a mech dives and surfaces in its home system
  | "seraphs" // Last Bastion (Lyra Keen): the two Seraphs rise, a lance to every rival piece destroyed (shared glyph)
  | "fragment" // Crimson (Homesick Phantom): reality breaks like a mirror, a phantom fleet steps out
  | "breach" // Crimson: a rift in space is torn open, set ablaze, quenched or stitched shut
  | "sever" // Crimson (Sever): a crimson shear arc cuts the wormhole mouth, its lips drift apart and go dark
  | "signal" // Ral Nel (Director Nel): a corrupted carrier wave, packets hijack the turn order
  | "survival" // Ral Nel (Survival Instinct): an alarm ping, ships answer from the next system
  | "dispatch" // Ral Nel (Last Dispatch): a parting lance from the retreating flagship
  | "coil" // Firmament (Sharsiss): a shadow serpent coils around a home, a knife flashes in its back
  | "orchestra" // Obsidian (The Blade's Orchestra): the home turns to black glass, strings to puppets
  | "eternity" // Obsidian (Sharsiss Hollow): an obsidian shell cracks, the planets burn awake
  | "starforge" // Muaat Star Forge: the war sun's core swells, ships are forged out along ember trails
  | "warsunnova" // Muaat Prototype War Sun II (PAX): the containment core vents, heat fills the system edge to edge
  | "orbitaldrop" // Sol Orbital Drop: two heavy capsules land in dust, infantry chevrons stand up
  | "assimilate" // L1Z1X Assimilate: red circuits crawl over the planet, glitch bands, scan flip
  | "sleeper" // Titans Awaken: the sleeper rune cracks, an armoured PDS tower rises out of the planet
  | "edict" // Mahact Edict: a crimson gene helix drags a rival's command token into the fleet pool
  | "indoctrinate" // Yin Indoctrination: the rival soldier is spun into the egg and comes out Yin
  | "foresight" // Naalu Foresight: violet after-images blink out, the strategy token clicks down
  | "mitosis" // Arborec Mitosis: a spore puff, a vine curls up and an infantry sprouts
  | "reclamation" // Winnu Reclamation: the imperial sigil stamps Mecatol, structures rise
  | "deorbit" // Saar Deorbit Barrage: asteroid chunks rain out of the field onto the planet
  | "biomes" // Hacan Production Biomes: golden stalks grow, coins fountain over the home
  | "peace" // Xxcha Peace Accords: a shell rim closes round the planet, garden fronds unfurl
  | "toll" // Keleres Artemiris: the Tribunii seal flashes, two influence chips fly away
  | "plot" // Firmament: a face-down plot card slides in, a rival's control token is pinned
  | "watcher" // Empyrean Watcher: the mech's black wing closes over the played card, the card turns to dust
  | "liberate" // Last Bastion Liberate: a rally flag is planted, an infantry drops in
  | "mageon"; // Yssaril Mageon Implants: a face-down hand slides out of the shadow, one card peels away

/** `pod`: the landing of that pod of the Yin hero, heard only when so many really land. */
export type HeroFxSound = { at: number; name: SoundName; pod?: number } & SoundOpts;

// Resolved public events, not generic component-use notifications. Area order is significant.
export type EncoreMark = "icon" | "mirrorswap" | "sundered" | "subatomic" | "parasite" | "seethe" | "nanomachines" | "visionaria";
const gain = { self: true, kinds: ["gain"] } satisfies NonNullable<HeroFxRecipe["area"]>;
export const ENCORE_BOARD_FX: Record<EncoreMark, HeroFxRecipe> = {
  // The white iron standard above Ordinian's artillery dust (cardLore.ts, bastionbt).
  icon: {
    mark: "icon", area: gain, target: "token", tone: "255 216 135", dim: 0.57, ms: 4600,
    sounds: [{ at: 520, name: "arriveHeavy", rate: 0.53 }, { at: 1770, name: "fleetEnter", rate: 0.67 }],
  },
  // Ravin's degraded copies, exiles between dimensions and the duranium beam
  // (cardLore.ts: crimsonagent, sundered, subatomic). The same red seam cuts all three.
  mirrorswap: {
    mark: "mirrorswap", area: gain, target: "token", tone: "255 49 69", dim: 0.55, ms: 4200,
    sounds: [{ at: 330, name: "retreat", rate: 0.55 }, { at: 2730, name: "arriveHeavy", rate: 0.65 }],
  },
  sundered: {
    mark: "sundered", area: gain, target: "token", tone: "255 49 69", dim: 0.64, ms: 4100,
    sounds: [{ at: 300, name: "fleetEnter", rate: 0.56 }, { at: 1940, name: "explosionHeavy", rate: 0.48 }],
  },
  subatomic: {
    mark: "subatomic", area: gain, target: "home", tone: "255 49 69", dim: 0.52, ms: 3700,
    sounds: [{ at: 210, name: "retreat", reverse: true, rate: 0.6 }, { at: 2120, name: "arriveHeavy", rate: 0.52 }],
  },
  // The watch officer's black veins (cardLore.ts, parasite-obs) and black tar
  // (factionLore.ts, Obsidian); one victim vs the entire puppeted garrison.
  parasite: {
    mark: "parasite", area: gain, target: "planet", tone: "186 116 255", dim: 0.5, ms: 3600,
    sounds: [{ at: 140, name: "warSunEnter", rate: 0.43 }, { at: 2060, name: "podLand", rate: 0.5 }],
  },
  seethe: {
    mark: "seethe", area: gain, target: "planet", tone: "186 116 255", dim: 0.61, ms: 4500,
    sounds: [{ at: 210, name: "sustain", rate: 0.45 }, { at: 2250, name: "explosionHeavy", rate: 0.43, gain: 0.5 }],
  },
  // Grey metal dust knits plating; the Kieros lift etched crystal plates out of Ikatena
  // (cardLore.ts, nanomachines and deepwroughtbt).
  nanomachines: {
    mark: "nanomachines", area: gain, target: "home", tone: "153 243 234", dim: 0.52, ms: 3600,
    sounds: [{ at: 150, name: "sustain", rate: 0.57 }, { at: 2200, name: "podLand", rate: 0.7 }],
  },
  visionaria: {
    mark: "visionaria", area: gain, target: "home", tone: "90 234 255", dim: 0.6, ms: 5200,
    sounds: [{ at: 100, name: "warSunEnter", rate: 0.4 }, { at: 2440, name: "sustain", rate: 0.67 }],
  },
};

export type HeroFxRecipe = {
  /** Przyciemnienie całej planszy (0–1). */
  dim?: number;
  /** Fala przez całą planszę: skan (lewa -> prawa), świt, zakłócenia obrazu, mgła. */
  sweep?: "scan" | "dawn" | "static" | "mist";
  /** Cienie statków przepływające nad planszą (typy jednostek AsyncTI4). */
  shadows?: string[];
  target: FxTarget;
  mark: FxMark;
  /** Kolor efektu (rgb), domyślnie kolor gracza. */
  tone?: string;
  /** Czas efektu (ms). */
  ms: number;
  /** Dźwięki efektu (ms od startu, próbki walki — `battleSound`; `rate`/`reverse` jak tam). */
  sounds?: HeroFxSound[];
  /** Błysk całej planszy (ms od startu). */
  flashAt?: number;
  /** Chwila (ms), w której wymieniony kafel odsłania nowy (pod błyskiem); domyślnie od razu. */
  revealAt?: number;
  /** Wstrząsy planszy: chwila (ms od startu), siła (px), czas (ms). */
  quake?: { at: number; px: number; ms: number }[];
  /**
   * Miejsce zdolności z faktów `area` wpisu (np. Sol: systemy, z których zniknęły jego żetony);
   * `target` zostaje zapasem, gdy wpis takich faktów nie ma.
   */
  area?: { self: boolean; kinds: HeroArea["kind"][] };
  /**
   * The hero's effect IS a decision it opens (`production`: Letani Miasmiala's production grant):
   * the whole moment - scene and board effect - plays once that decision has closed, for every
   * player, and the board effect lands in the systems it went through. Without it the moment
   * plays at once and the hero's windows wait for it (``diceGate`` scene).
   */
  after?: "production";
};

/**
 * Deepwrought Oceanbound (RULES.md 62.26) - no portrait: where their units begin coexisting the
 * water rises (ripples, a swell, bubbles) as the ocean card enters play.
 */
export const TIDE_BOARD_FX: HeroFxRecipe = {
  dim: 0.18,
  target: "token",
  mark: "tide",
  tone: "70 220 215",
  ms: 2800,
  area: { self: true, kinds: ["gain"] },
  sounds: [
    { at: 0, name: "warSunEnter", gain: 0.3, rate: 0.5 },
    { at: 500, name: "podLand", gain: 0.35, rate: 0.5 },
    { at: 1100, name: "retreat", gain: 0.25, rate: 0.6 },
  ],
};

/** Eanautic returns home: it dives where it coexisted and surfaces in the home system. */
export const DIVE_BOARD_FX: HeroFxRecipe = {
  dim: 0.22,
  target: "border",
  mark: "dive",
  tone: "70 220 215",
  ms: 3400,
  area: { self: true, kinds: ["gain"] },
  sounds: [
    { at: 0, name: "mechPowerDown", gain: 0.4, rate: 0.9 },
    { at: 500, name: "podLand", gain: 0.35, rate: 0.45 },
    { at: 1900, name: "mechStep", gain: 0.55, rate: 0.7 },
    { at: 2000, name: "podLand", gain: 0.4, rate: 0.6 },
  ],
};

const CRIMSON_TONE = "226 46 62";
const CRIMSON_AREA: HeroFxRecipe["area"] = { self: true, kinds: ["gain"] };

/**
 * Crimson Rebellion (RULES.md 62.28) - no portrait, each effect plays over its own system(s):
 * a breach torn open (a ripping crack, the token drops), set ablaze (a rising hiss, an eruption),
 * quenched (a falling tone) or stitched shut (five quick ticks and a thud); and Sever (a crimson
 * shear arc through a wormhole mouth, `CrimsonFxMarks.tsx`).
 */
export const CRIMSON_BOARD_FX: Record<CrimsonFx, HeroFxRecipe> = {
  breachopen: {
    dim: 0.2,
    target: "token",
    mark: "breach",
    tone: CRIMSON_TONE,
    ms: 2400,
    area: CRIMSON_AREA,
    sounds: [
      { at: 0, name: "plasma", gain: 0.35, rate: 0.6 },
      { at: 260, name: "armorHit", gain: 0.4, rate: 0.7 },
      { at: 1000, name: "impact", gain: 0.35, rate: 0.9 },
    ],
  },
  breachignite: {
    dim: 0.28,
    target: "token",
    mark: "breach",
    tone: CRIMSON_TONE,
    ms: 2800,
    quake: [{ at: 1250, px: 3, ms: 350 }],
    area: CRIMSON_AREA,
    sounds: [
      { at: 0, name: "missile", gain: 0.35, rate: 1.4 },
      { at: 1200, name: "explosion", gain: 0.5, rate: 0.75 },
      { at: 1350, name: "warSunEnter", gain: 0.3, rate: 1.5 },
    ],
  },
  breachquiet: {
    dim: 0.16,
    target: "token",
    mark: "breach",
    tone: "150 74 92",
    ms: 2400,
    area: CRIMSON_AREA,
    sounds: [
      { at: 0, name: "mechPowerDown", gain: 0.4, rate: 0.8 },
      { at: 1250, name: "diceClack", gain: 0.35, rate: 0.7 },
    ],
  },
  breachseal: {
    dim: 0.16,
    target: "token",
    mark: "breach",
    tone: CRIMSON_TONE,
    ms: 2400,
    area: CRIMSON_AREA,
    sounds: [
      { at: 300, name: "diceClack", gain: 0.3, rate: 1.6 },
      { at: 450, name: "diceClack", gain: 0.3, rate: 1.7 },
      { at: 600, name: "diceClack", gain: 0.3, rate: 1.8 },
      { at: 750, name: "diceClack", gain: 0.3, rate: 1.9 },
      { at: 900, name: "diceClack", gain: 0.3, rate: 2.0 },
      { at: 1750, name: "podLand", gain: 0.35, rate: 0.8 },
    ],
  },
  sever: {
    dim: 0.28,
    target: "token",
    mark: "sever",
    tone: CRIMSON_TONE,
    ms: 2800,
    area: CRIMSON_AREA,
    // The wormhole's hum, the long low shear across its mouth, then its light dying.
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.25, rate: 0.9 },
      { at: 900, name: "laser", gain: 0.4, rate: 0.45 },
      { at: 1500, name: "mechPowerDown", gain: 0.35, rate: 0.9 },
    ],
  },
};

/** Bohaterowie zaimplementowani w silniku (`core/hooks/factions/*`). */
const RALNEL_TONE = "120 236 196";
const RALNEL_AREA: HeroFxRecipe["area"] = { self: true, kinds: ["gain"] };

/**
 * The Ral Nel Consortium (RULES.md 62.29) - no portrait, each effect plays over its own system(s):
 * Survival Instinct (an alarm ping in the active system, the ships answer from the adjacent one -
 * a sonar blip, then engines and an arrival) and Last Dispatch (the retreating flagship's parting
 * lance - a charge, the shot, the kill).
 */
export const RALNEL_BOARD_FX: Record<RalNelFx, HeroFxRecipe> = {
  survival: {
    dim: 0.2,
    target: "border",
    mark: "survival",
    tone: RALNEL_TONE,
    ms: 3000,
    area: RALNEL_AREA,
    sounds: [
      { at: 0, name: "sustain", gain: 0.3, rate: 1.9 },
      { at: 380, name: "sustain", gain: 0.25, rate: 1.9 },
      { at: 900, name: "fleetEnter", gain: 0.45, rate: 1.25 },
      { at: 2200, name: "arrive", gain: 0.4, rate: 1.1 },
    ],
  },
  dispatch: {
    dim: 0.3,
    target: "token",
    mark: "dispatch",
    tone: "255 196 92",
    ms: 2600,
    quake: [{ at: 1150, px: 4, ms: 400 }],
    area: RALNEL_AREA,
    sounds: [
      { at: 0, name: "retreatHorn", gain: 0.35, rate: 1.1 },
      { at: 600, name: "assaultCannon", gain: 0.45, rate: 1.2 },
      { at: 1100, name: "explosion", gain: 0.55, rate: 0.9 },
    ],
  },
};

const OBSIDIAN_TONE = "176 92 255";

/**
 * The Blade's Orchestra in three beats (ms from the start; `FirmamentFx.module.css` keyframes are
 * written against the same numbers on an 8000 ms clock). Source: the card text
 * (`te_abilities.json` bladesorchestra: "Flip your home system ... and all of your in-play plot
 * cards") and its lore (`cardLore.ts` bladesorchestra: "every cut falls in rhythm").
 */
export const ORCHESTRA_BEATS = {
  /** Beat 1: the home tile is edge-on - the Obsidian side is swapped in underneath. */
  turn: 2200,
  /** ...and lands face up, with weight. */
  land: 2700,
  /** Beat 2: the revealed plot cards turn face up (the first one; the rest follow 200 ms apart). */
  plots: 3800,
  /** The strings to the puppeted homes snap taut. */
  taut: 5300,
  /** Beat 3: one cut on every puppeted home, all on this beat. */
  cut: 5600,
} as const;

/**
 * Its portrait scene before the board (`ObsidianScene`): the same three beats - portrait edge-on
 * 2000 / lands 2400, plots face up from 3200, strings taut 4500 and one cut 4800.
 */
export const ORCHESTRA_SCENE_MS = 6000;

/**
 * The Obsidian (RULES.md 62.30) - board effects without a portrait:
 * - **The Blade's Orchestra** (`orchestra`, areas = the flipped home first, then the puppeted
 *   homes; `plots` = cards revealed): the board falls dark under the mist; (1) a slab of black glass
 *   settles on the home and turns over like a tile - edge-on the Obsidian side is swapped in, it
 *   lands with a thud; (2) the revealed plot cards rise out of the home face down and turn face up;
 *   (3) strings run from the home to every puppet's home, snap taut, and one blade cut falls on
 *   every puppet at the same instant. No flash: weight comes from the dark, the quakes and the sound.
 */
export const OBSIDIAN_BOARD_FX: Record<ObsidianFx, HeroFxRecipe> = {
  orchestra: {
    dim: 0.6,
    sweep: "mist",
    target: "token",
    mark: "orchestra",
    tone: OBSIDIAN_TONE,
    ms: 8000,
    revealAt: ORCHESTRA_BEATS.turn,
    quake: [
      { at: ORCHESTRA_BEATS.land, px: 4, ms: 520 },
      { at: ORCHESTRA_BEATS.cut, px: 5, ms: 640 },
    ],
    area: { self: true, kinds: ["gain"] },
    sounds: [
      { at: 0, name: "mechPowerDown", gain: 0.45, rate: 0.5, reverse: true },
      { at: 1800, name: "warSunEnter", gain: 0.35, rate: 0.5 },
      { at: ORCHESTRA_BEATS.land, name: "armorHit", gain: 0.5, rate: 0.5 },
      { at: ORCHESTRA_BEATS.land, name: "explosionHeavy", gain: 0.45, rate: 0.55 },
      { at: ORCHESTRA_BEATS.plots, name: "mechStep", gain: 0.45, rate: 0.55 },
      { at: ORCHESTRA_BEATS.taut, name: "laser", gain: 0.22, rate: 0.4 },
      { at: ORCHESTRA_BEATS.cut, name: "armorHit", gain: 0.6, rate: 0.45 },
      { at: ORCHESTRA_BEATS.cut, name: "explosionHeavy", gain: 0.5, rate: 0.5 },
      { at: 6600, name: "mechPowerDown", gain: 0.3, rate: 0.6 },
    ],
  },
};


// Homesick Phantom - Fragment Reality (RULES.md 62.28): shadows of the phantom fleet cross the
// darkened board; over the combat's system reality cracks like a mirror, its shards drift apart
// (some show ships of another reality), then slam together at the flash and the phantom fleet
// steps out. Sound: glass-like cracks, a swelling void hum, the slam, heavy arrivals.
const FRAGMENT_REALITY: HeroFxRecipe = {
  dim: 0.58,
  shadows: ["dn", "ca", "dd"],
  area: { self: true, kinds: ["crimson_fragment"] },
  target: "active",
  mark: "fragment",
  tone: CRIMSON_TONE,
  ms: 6000,
  flashAt: 3100,
  revealAt: 3100,
  quake: [
    { at: 550, px: 2, ms: 300 },
    { at: 3100, px: 7, ms: 700 },
  ],
  sounds: [
    { at: 0, name: "warSunEnter", gain: 0.4, rate: 0.5 },
    { at: 500, name: "armorHit", gain: 0.4, rate: 2.2 },
    { at: 650, name: "armorHit", gain: 0.35, rate: 2.6 },
    { at: 820, name: "diceThrow", gain: 0.4, rate: 1.6 },
    { at: 1600, name: "plasma", gain: 0.3, rate: 0.5 },
    { at: 3100, name: "explosionHeavy", gain: 0.7, rate: 0.85 },
    { at: 3250, name: "arriveHeavy", gain: 0.6, rate: 0.9 },
    { at: 3600, name: "fleetEnter", gain: 0.5, rate: 1.0 },
  ],
};

export const HERO_BOARD_FX: Record<string, HeroFxRecipe> = {
  // Sharsiss - The Blade Beckons - Knife in the Back (RULES.md 62.30): the board dims to a starless
  // void; around each home whose player now holds a control token on a plot a serpent (Sharsiss is
  // a Druaa, the "serpentine race", base.json) winds twice, head first, and tightens - at the flash
  // the sword Obsidian comes down and pins a plot card with a control token beside the planet. Sound: a low reversed hiss, scales sliding, the stab.
  firmamenthero: {
    dim: 0.55,
    sweep: "mist",
    area: { self: true, kinds: ["firmament_coil"] },
    target: "units",
    mark: "coil",
    tone: "120 132 255",
    ms: 5200,
    flashAt: 3200,
    quake: [{ at: 3200, px: 3, ms: 380 }],
    sounds: [
      { at: 0, name: "mechPowerDown", gain: 0.35, rate: 0.7, reverse: true },
      { at: 700, name: "retreat", gain: 0.3, rate: 0.5 },
      { at: 1700, name: "retreat", gain: 0.25, rate: 0.6 },
      { at: 3150, name: "rifleShot", gain: 0.35, rate: 0.6 },
      { at: 3200, name: "armorHit", gain: 0.5, rate: 1.3 },
    ],
  },
  // Sharsiss Hollow - The Blade Revealed - Eternity's End (RULES.md 62.30): every system with an
  // Obsidian planet is sealed in a faceted shell of black glass (factionLore.ts); at the flash the
  // shells burst and the planets the Obsidian control burn violet - all of them readied at once. Sound: glass straining, the shatter, a
  // rising roar.
  obsidianhero: {
    dim: 0.5,
    sweep: "dawn",
    area: { self: true, kinds: ["obsidian_eternity"] },
    target: "units",
    mark: "eternity",
    tone: OBSIDIAN_TONE,
    ms: 5000,
    flashAt: 2400,
    quake: [{ at: 2400, px: 4, ms: 500 }],
    sounds: [
      { at: 0, name: "sustain", gain: 0.3, rate: 0.5 },
      { at: 900, name: "armorHit", gain: 0.3, rate: 0.7 },
      { at: 2350, name: "armorHit", gain: 0.55, rate: 0.5 },
      { at: 2400, name: "explosion", gain: 0.45, rate: 1.4 },
      { at: 2800, name: "warSunEnter", gain: 0.4, rate: 1.1 },
    ],
  },
  // Void Transference (no limit on non-fighter ships): the board darkens under ship shadows (the
  // armada that blots out a sun, factions/base.json:341) and behind each Letnev fleet two ranks of
  // its own shadows come out of the dark, two for each real non-fighter ship, in free space only
  // (T-0043, T-0133).
  letnevhero: {
    dim: 0.6,
    shadows: ["dn", "fs", "dn", "ca", "dn"],
    target: "ships",
    mark: "legion",
    tone: "255 70 60",
    ms: 5200,
    sounds: [
      { at: 0, name: "fleetEnter", gain: 0.7, rate: 0.7 },
      { at: 1000, name: "arrive", gain: 0.4, rate: 0.7 },
      { at: 1700, name: "arrive", gain: 0.45, rate: 0.6 },
      { at: 2400, name: "arriveHeavy", gain: 0.6, rate: 0.8 },
    ],
  },
  // Overgrowth: produkcja wszędzie, gdzie są siły naziemne — zieleń i zarodniki wyrastają z planet.
  // Plays after the production (user decision 2026-12-01): the bloom shows what grew.
  arborechero: {
    after: "production",
    dim: 0.25,
    area: { self: true, kinds: ["gain"] },
    target: "ground",
    mark: "bloom",
    tone: "120 230 110",
    ms: 4400,
    sounds: [{ at: 200, name: "fleetEnter", gain: 0.35, rate: 0.5 }],
  },
  // Twilight Directive: żetony dowodzenia Sol wracają z planszy — złota fala zmierzchu, a z każdego
  // systemu, z którego zniknął żeton, w niebo unosi się słup światła z żetonem.
  solhero: {
    dim: 0.3,
    sweep: "dawn",
    area: { self: true, kinds: ["token_removed"] },
    target: "units",
    mark: "beam",
    tone: "255 205 90",
    ms: 4400,
    sounds: [{ at: 600, name: "sunfire", gain: 0.35, rate: 0.8 }],
  },
  // Genetic Memory (Rin, the Master's Legacy: replace each non-unit-upgrade technology with one of
  // the same colour). The Hylar are aquatic and their Universities are laboratories under the sea
  // (factions/base.json:203, ANIMATIONS_LORE.md, T-0043): over the Jol-Nar home system one
  // laboratory tank fills with water; each swapped card (`heroTechs`, one per `tech` fact) sinks
  // away and its replacement settles through the water. Sound: a low water swell, a muffled settle.
  jolnarhero: {
    dim: 0.35,
    target: "home",
    mark: "labtank",
    tone: "90 180 255",
    ms: 5200,
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.3, rate: 0.55 },
      { at: 1300, name: "retreat", gain: 0.25, rate: 0.65 },
      { at: 3000, name: "podLand", gain: 0.3, rate: 0.5 },
    ],
  },
  // Sanction of the Quieron: darmowa produkcja — szlaki handlowe zbiegają się do systemu,
  // karawany niosą towar, deszcz trade goods i wielka moneta Quieron nad produkcją.
  hacanhero: {
    dim: 0.3,
    target: "active",
    mark: "coins",
    tone: "255 200 70",
    ms: 4600,
    sounds: [
      { at: 0, name: "fleetEnter", gain: 0.35, rate: 1.4 },
      { at: 1300, name: "diceThrow", gain: 0.5, rate: 1.3 },
      { at: 1900, name: "diceThrow", gain: 0.4, rate: 1.5 },
      { at: 2500, name: "sustain", gain: 0.4, rate: 1.5 },
    ],
  },
  // Ipswitch, Loose Cannon - Sleeper Cell (T-0162; the battle version is `HERO_BATTLE_FX`): over
  // the combat system chains pay out and clamp onto the far side; every ship really taken comes
  // back as a wreck's plates hauled along a chain and welded in Mentak orange into a ship of that
  // type (shared glyph `salvage`). Used at combat start, so the real moment usually takes none
  // yet and shows the empty berth. Sound: a slow chain rattle, the clamp, a hiss of the weld.
  mentakhero: {
    dim: 0.35,
    target: "active",
    mark: "salvage",
    tone: "255 140 60",
    ms: 4800,
    sounds: [
      { at: 0, name: "mechPowerDown", gain: 0.35, rate: 0.7, reverse: true },
      { at: 300, name: "diceClack", gain: 0.25, rate: 0.7 },
      { at: 600, name: "diceClack", gain: 0.25, rate: 0.75 },
      { at: 900, name: "diceClack", gain: 0.25, rate: 0.7 },
      { at: 1250, name: "armorHit", gain: 0.45, rate: 0.6 },
      { at: 3000, name: "plasma", gain: 0.3, rate: 0.7 },
    ],
  },
  // Brood Swarm: prosto do lądowania — rój N'orr nurkuje w system inwazji, szpony tną planetę
  // i zostaje żarząca się rana.
  sardakkhero: {
    dim: 0.35,
    target: "active",
    mark: "slash",
    tone: "255 60 50",
    ms: 4200,
    quake: [{ at: 1500, px: 5, ms: 500 }],
    sounds: [
      { at: 0, name: "fleetEnter", gain: 0.5, rate: 1.6 },
      { at: 700, name: "dropPod", gain: 0.5, rate: 1.3 },
      { at: 1500, name: "impact", gain: 0.7, rate: 1.3 },
      { at: 1620, name: "impact", gain: 0.6, rate: 1.1 },
      { at: 1740, name: "groundBlast", gain: 0.7 },
    ],
  },
  // Sins of the Father: primary dowolnej karty strategii — korona dawnego imperium stempluje
  // Mecatol Rex, laur się zamyka, a promienie władzy rozchodzą się przez całą planszę.
  winnuhero: {
    dim: 0.35,
    target: "mecatol",
    mark: "crown",
    tone: "255 210 90",
    ms: 4800,
    sweep: "dawn",
    sounds: [
      { at: 300, name: "arriveHeavy", gain: 0.7, rate: 0.6 },
      { at: 1200, name: "sunfire", gain: 0.3, rate: 0.7 },
    ],
  },
  // Xxekir Grom (place up to 4 PDS or mechs on planets you control, te_leaders.json:208). The
  // Xxcha are shelled reptiles (factions/base.json:938, ANIMATIONS_LORE.md, T-0043): over each
  // planet that got pieces a shell grows out ring by ring, one growth ring of scutes per unit
  // really placed there (`heroUnits`). Sound: a slow armoured settle.
  "xxchahero-te": {
    dim: 0.3,
    area: { self: true, kinds: ["gain"] },
    target: "defense",
    mark: "carapace",
    tone: "110 230 190",
    ms: 4800,
    sounds: [
      { at: 300, name: "sustain", gain: 0.45, rate: 0.7 },
      { at: 2600, name: "arriveHeavy", gain: 0.4, rate: 0.6 },
    ],
  },
  // Helix Protocol (move any ships to systems with your command token): the Shikrai are birds and
  // fly in flocks (factions/pok.json:3, ANIMATIONS_LORE.md) - the ships that really arrived (fact
  // `hero_ship`) swirl in as one murmuration and settle on the command token. No stand-in shadows:
  // every ship drawn is one the card moved (T-0043).
  argenthero: {
    dim: 0.4,
    area: { self: true, kinds: ["gain"] },
    target: "ships",
    mark: "flock",
    tone: "255 150 60",
    ms: 4600,
    sounds: [
      { at: 0, name: "fleetEnter", gain: 0.6, rate: 1.2 },
      { at: 2700, name: "arrive", gain: 0.5 },
    ],
  },
  // Dannel of the Tenth commits up to 3 infantry: one small pod (Yin Spinner, cardLore.ts) for each
  // that was really placed comes down, opens, and the soldier stands there. The violet, the pink rim
  // and the small golden light are the emblem (assets/factions/yin.png). Quiet on purpose, the card
  // is three men (user, 2026-12-04). Sound: one landing for each pod, one soft opening.
  yinhero: {
    dim: 0.2,
    area: { self: true, kinds: ["gain"] },
    target: "ground",
    mark: "drop",
    tone: "178 92 220",
    ms: 2800,
    sounds: [
      { at: 800, name: "podLand", gain: 0.3, rate: 1.3, pod: 0 },
      { at: 980, name: "podLand", gain: 0.26, rate: 1.4, pod: 1 },
      { at: 1160, name: "podLand", gain: 0.26, rate: 1.35, pod: 2 },
      { at: 1400, name: "mechPowerDown", gain: 0.2, rate: 1.5 },
    ],
  },
  // Dark Space Navigation: flagowiec i pancerniki wychodzą z mroku — zakłócony obraz, siatka
  // materializacji i cienie okrętów.
  l1z1xhero: {
    dim: 0.55,
    sweep: "static",
    shadows: ["dn", "fs", "dn"],
    area: { self: true, kinds: ["gain"] },
    target: "ships",
    mark: "warp",
    tone: "210 60 60",
    ms: 4600,
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.5, rate: 1.3 },
      { at: 1200, name: "arriveHeavy", gain: 0.7 },
    ],
  },
  // Armageddon Relay: in the system next to a Saar dock (where the rivals lost their infantry and
  // fighters; without losses, the dock systems) the floating dock's relay fires a lance and a ring
  // of vitrified rock spreads - the card's own flavour is a hemisphere "scoured down to ash and
  // bedrock" (cardLore.ts:49, T-0043).
  saarhero: {
    dim: 0.45,
    area: { self: false, kinds: ["loss"] },
    target: "docks",
    mark: "relay",
    tone: "230 150 60",
    ms: 4400,
    quake: [{ at: 700, px: 6, ms: 700 }],
    sounds: [
      { at: 200, name: "missile", gain: 0.5, rate: 0.8 },
      { at: 700, name: "explosionHeavy", gain: 0.8, rate: 0.8 },
      { at: 1500, name: "armorHit", gain: 0.3, rate: 1.6 },
    ],
  },
  // Perfect Synthesis: Forge Legend — skan archeologów, runiczne pierścienie zgrywają się,
  // z kuźni tryskają iskry, wznosi się kryształ reliktu i rozkładają dwie karty strategii.
  naazhero: {
    dim: 0.35,
    sweep: "scan",
    target: "units",
    mark: "forge",
    tone: "110 220 160",
    ms: 4800,
    sounds: [
      { at: 300, name: "mechStep", gain: 0.6, rate: 1.2 },
      { at: 1300, name: "assaultCannon", gain: 0.45, rate: 1.4 },
      { at: 1500, name: "sustain", gain: 0.5, rate: 1.3 },
    ],
  },
  // C-Radium Geometry: Poison of the Nefishh - umysły rywali oddają notki; fioletowa mgła,
  // psioniczne oko i fale nad systemami Naalu.
  naaluhero: {
    dim: 0.5,
    sweep: "mist",
    target: "units",
    mark: "psi",
    tone: "185 120 255",
    ms: 4600,
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.35, rate: 1.6 },
      { at: 900, name: "sustain", gain: 0.4, rate: 0.6 },
    ],
  },
  // Dimensional Anchor: Event Horizon — z każdego doku Cabal (Dimensional Tear) otwiera się
  // wir, macki sięgają do SĄSIEDNICH systemów i wciągają ich okręty; plansza tonie w mroku i drży.
  cabalhero: {
    dim: 0.7,
    target: "docks",
    mark: "maw",
    tone: "200 30 70",
    ms: 6000,
    quake: [
      { at: 400, px: 3, ms: 900 },
      { at: 2600, px: 5, ms: 700 },
    ],
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.7, rate: 0.45 },
      { at: 900, name: "explosionHeavy", gain: 0.6, rate: 0.5, reverse: true, endIn: 1700 },
      { at: 2600, name: "arriveHeavy", gain: 0.9, rate: 0.6 },
    ],
  },
  // Geoform: Elysium budzi się jako tytan — plansza drży, z planety wychodzą szczeliny magmy,
  // rdzeń tytana wznosi się w pancernych płytach, a trzy strzały SPACE CANNON 5 (x3) mkną w niebo.
  titanshero: {
    dim: 0.5,
    target: "planet",
    mark: "awaken",
    tone: "255 110 170",
    ms: 6200,
    quake: [
      { at: 0, px: 3, ms: 1300 },
      { at: 1500, px: 7, ms: 800 },
    ],
    sounds: [
      { at: 0, name: "mechStep", gain: 0.8, rate: 0.5 },
      { at: 700, name: "mechStep", gain: 0.9, rate: 0.45 },
      { at: 1500, name: "explosionHeavy", gain: 0.7, rate: 0.55 },
      { at: 2900, name: "assaultCannon", gain: 0.6 },
      { at: 3250, name: "assaultCannon", gain: 0.55, rate: 1.1 },
      { at: 3600, name: "assaultCannon", gain: 0.5, rate: 1.2 },
    ],
  },
  // Singularity Reactor: the board darkens, both systems tear open into counter-rotating
  // wormhole vortices joined by an azure tether; the old tiles lift, fold and fly along the arc
  // to trade places; under the flash the swapped board is revealed, the vortices collapse in
  // ripples. Sound: a low wormhole hum, a reversed rush (space folding), the snap, settling.
  ghosthero: {
    dim: 0.45,
    target: "swapped",
    mark: "rift",
    tone: "110 190 255",
    ms: 7600,
    flashAt: 4200,
    revealAt: 4250,
    quake: [
      { at: 1300, px: 2, ms: 1400 },
      { at: 4200, px: 7, ms: 900 },
    ],
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.6, rate: 0.5 },
      { at: 900, name: "laser", gain: 0.35, rate: 0.45 },
      { at: 1500, name: "explosionHeavy", gain: 0.7, rate: 0.7, reverse: true, endIn: 2600 },
      { at: 2400, name: "fleetEnter", gain: 0.45, rate: 0.6 },
      { at: 4200, name: "explosionHeavy", gain: 0.95, rate: 0.55 },
      { at: 4260, name: "sunfire", gain: 0.55, rate: 0.6 },
      { at: 4900, name: "arriveHeavy", gain: 0.7, rate: 0.7 },
      { at: 5600, name: "warSunEnter", gain: 0.3, rate: 0.7 },
    ],
  },
  // Multiverse Shift (Conservator Procyon, RULES.md 62.20; leaders/pok.json:963): the board sinks
  // into the void (heavy dim + drifting mist); in every planetless system the frontier token
  // settles on a dark disc; where the Empyrean have ships the wings fold over the token
  // and reveal the explored system's star chart. No eye: the Empyrean are
  // faceless and the eye is the Obsidian's emblem (ANIMATIONS_LORE.md, T-0043). Sound: a deep
  // void hum, the wing's slow rush, a muffled landing, a fading low tone.
  empyreanhero: {
    dim: 0.62,
    sweep: "mist",
    area: { self: true, kinds: ["frontier", "explore"] },
    target: "ships",
    mark: "voidwing",
    tone: "170 110 255",
    ms: 7000,
    quake: [{ at: 3700, px: 2, ms: 600 }],
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.55, rate: 0.42 },
      { at: 600, name: "fleetEnter", gain: 0.35, rate: 0.45 },
      { at: 2100, name: "explosionHeavy", gain: 0.45, rate: 0.5, reverse: true, endIn: 1600 },
      { at: 3700, name: "explosionHeavy", gain: 0.4, rate: 0.45 },
      { at: 5200, name: "warSunEnter", gain: 0.3, rate: 0.35 },
    ],
  },
  // Guild of Spies (Kyver, Blade and Key, RULES.md 62.22): the board sinks into jungle mist; over
  // EVERY rival's home system shadows and fronds close in, an eye slit opens in the dark and
  // settles into a glowing keyhole, a key slides in and turns; at the flash a blade slashes the
  // lock open, a card rises out of the cut and drifts away while torn shards scatter (the card
  // taken or the 3 random discards). Sound: a low creeping hum, the lock's clicks, the blade's
  // swish and a soft whoosh of the stolen card.
  yssarilhero: {
    dim: 0.65,
    sweep: "mist",
    area: { self: true, kinds: ["kyver"] },
    target: "units",
    mark: "keyhole",
    tone: "120 235 150",
    ms: 6800,
    flashAt: 3000,
    quake: [{ at: 3000, px: 2, ms: 300 }],
    sounds: [
      { at: 0, name: "fleetEnter", gain: 0.3, rate: 0.4 },
      { at: 900, name: "mechStep", gain: 0.3, rate: 1.7 },
      { at: 2000, name: "diceClack", gain: 0.45, rate: 0.5 },
      { at: 2300, name: "diceClack", gain: 0.4, rate: 0.42 },
      { at: 2950, name: "laser", gain: 0.45, rate: 1.6 },
      { at: 3000, name: "impact", gain: 0.3, rate: 1.4 },
      { at: 3300, name: "retreat", gain: 0.3, rate: 1.4 },
    ],
  },
  // cardLore.ts:22 — the Archon raises a golden hand. Its command pulls the fleet
  // across the board; six armoured gates drive home at the point of collision.
  mahacthero: {
    dim: 0.68,
    area: { self: true, kinds: ["benediction_origin", "benediction"] },
    target: "ships",
    mark: "benediction",
    tone: "230 50 70",
    ms: 7200,
    flashAt: 3400,
    quake: [{ at: 3400, px: 5, ms: 700 }],
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.5, rate: 0.5 },
      { at: 900, name: "explosionHeavy", gain: 0.4, rate: 0.55, reverse: true, endIn: 1400 },
      { at: 1600, name: "fleetEnter", gain: 0.6, rate: 0.8 },
      { at: 2300, name: "diceClack", gain: 0.45, rate: 0.45 },
      { at: 2600, name: "diceClack", gain: 0.4, rate: 0.38 },
      { at: 3400, name: "armorHit", gain: 0.6, rate: 0.55 },
      { at: 3450, name: "explosionHeavy", gain: 0.6, rate: 0.6 },
      { at: 4600, name: "warSunEnter", gain: 0.3, rate: 0.4 },
    ],
  },
  // Polymorphic Algorithm: Devour World (UNIT.DSGN.FLAYESH, RULES.md 62.24): the board glitches
  // into blood-red static; over the devoured system a hexagonal viral lattice blinks in, cell by
  // cell (the infection spreads); six data tendrils crawl from the tile rim onto the PLANET and a
  // corrupted ring of code segments spins around it; at the flash the planet implodes - a black
  // core swallows it, its shards are torn outward and sucked back in - then a glowing tech core
  // (the gained technology) rises out of the husk and the Nekro sigil burns over it. Sound: a
  // low glitch hum, data chirps, the reversed suction of the implosion, a heavy impact and the
  // dying whine of the planet's grid.
  nekrohero: {
    dim: 0.55,
    sweep: "static",
    area: { self: true, kinds: ["nekro_devour"] },
    target: "units",
    mark: "devour",
    tone: "235 30 45",
    ms: 6600,
    flashAt: 3000,
    quake: [{ at: 3000, px: 4, ms: 600 }],
    sounds: [
      { at: 0, name: "plasma", gain: 0.35, rate: 0.35 },
      { at: 700, name: "laser", gain: 0.3, rate: 2.2 },
      { at: 1100, name: "laser", gain: 0.25, rate: 2.6 },
      { at: 1600, name: "explosionHeavy", gain: 0.45, rate: 0.5, reverse: true, endIn: 1400 },
      { at: 3000, name: "impact", gain: 0.55, rate: 0.6 },
      { at: 3050, name: "explosionHeavy", gain: 0.5, rate: 0.7 },
      { at: 3900, name: "mechPowerDown", gain: 0.4, rate: 0.8 },
    ],
  },
  // Probability Matrix: Time Warp (Ahk-Syl Siven, RULES.md 62.21): the board flickers like a
  // broken recording (static); over the flagship a chronometer unfolds, its hands spin backwards
  // ever faster while ghost hexes of other probabilities peel away; at the flash the dial bursts
  // into time ripples. Over every system with a Nomad command token an hourglass runs upward and
  // its chrono-lock splits open - the flagship may leave those systems this round. Sound: a low
  // temporal hum, a long reversed rush (time running back), the snap of the flash, a fading tick.
  nomadhero: {
    dim: 0.5,
    sweep: "static",
    area: { self: true, kinds: ["time_warp", "time_warp_token"] },
    target: "ships",
    mark: "timewarp",
    tone: "110 225 255",
    ms: 7200,
    flashAt: 3600,
    quake: [{ at: 3600, px: 4, ms: 800 }],
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.55, rate: 0.6 },
      { at: 700, name: "explosionHeavy", gain: 0.6, rate: 0.55, reverse: true, endIn: 2900 },
      { at: 1500, name: "laser", gain: 0.3, rate: 0.4, reverse: true },
      { at: 3600, name: "sunfire", gain: 0.55, rate: 0.7 },
      { at: 3650, name: "explosionHeavy", gain: 0.5, rate: 0.75 },
      { at: 4300, name: "armorHit", gain: 0.45, rate: 0.6 },
      { at: 5400, name: "diceClack", gain: 0.35, rate: 0.7 },
      { at: 5900, name: "diceClack", gain: 0.25, rate: 0.6 },
    ],
  },
  // Nova Seed: gwiazda systemu puchnie, korona zapada się w punkt, wybuch supernowej (błysk,
  // promienie dyfrakcyjne, rozszerzająca się powłoka gazu, ejekta), potem pulsująca mgławica.
  // Stary kafel znika pod błyskiem (revealAt); dźwięk niski: pomruk, wsysanie, głuchy huk.
  muaathero: {
    dim: 0.65,
    target: "nova",
    mark: "nova",
    tone: "255 130 50",
    ms: 9000,
    flashAt: 2850,
    revealAt: 3000,
    quake: [{ at: 2850, px: 6, ms: 900 }],
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.7, rate: 0.55 },
      { at: 400, name: "explosionHeavy", gain: 0.85, rate: 0.6, reverse: true, endIn: 2450 },
      { at: 2850, name: "explosionHeavy", gain: 1, rate: 0.5 },
      { at: 2950, name: "explosionHeavy", gain: 0.7, rate: 0.75 },
      { at: 3300, name: "sunfire", gain: 0.5, rate: 0.5 },
      { at: 4200, name: "warSunEnter", gain: 0.4, rate: 0.45 },
    ],
  },
  // Kuuasi Aun Jalatai - Overwing Zeta (RULES.md 62.25): the board darkens under the shadows of
  // the Keleres flagship, a cruiser and a destroyer; over the space combat the Tribunii seal (a
  // gold triple ring with the council's three-pointed star) unfolds, a wing of three chevrons -
  // the flagship in front - dives in out of hyperspace along streak trails; at the flash they
  // brake into the system and two arrival shockwaves roll out. Sound: engines spooling up, a
  // war-sun-like hyperspace exit, the heavy arrival thud and a sustain chime as the shields lock.
  keleresherokuuasi: {
    dim: 0.45,
    shadows: ["fs", "ca", "dd"],
    area: { self: true, kinds: ["keleres_overwing"] },
    target: "active",
    mark: "overwing",
    tone: "120 215 255",
    ms: 5600,
    flashAt: 2300,
    quake: [{ at: 2300, px: 3, ms: 500 }],
    sounds: [
      { at: 0, name: "fleetEnter", gain: 0.6, rate: 0.85 },
      { at: 1200, name: "warSunEnter", gain: 0.45, rate: 1.3 },
      { at: 2300, name: "arriveHeavy", gain: 0.8, rate: 0.9 },
      { at: 2350, name: "impact", gain: 0.45, rate: 0.7 },
      { at: 2900, name: "sustain", gain: 0.4, rate: 1.2 },
    ],
  },
  // Harka Leeds - Erwan's Covenant (RULES.md 62.25): a golden mist rolls over the board; above
  // the Keleres home a ring of face-down action cards fans out and spins; one by one they flip,
  // three of them (component actions) blaze gold and are laid in a fan while the others dim and
  // dissolve back into the deck; at the flash the covenant seal - the Council star
  // (`assets/factions/keleres.png`) on two crossed quills - closes over the drawn cards. Sound: the shuffle (a handful of dice clicks
  // played fast), three bright flicks for the drawn cards, a soft sustain chime at the seal.
  keleresheroharka: {
    dim: 0.4,
    sweep: "mist",
    area: { self: true, kinds: ["keleres_covenant"] },
    target: "units",
    mark: "covenant",
    tone: "245 196 92",
    ms: 5400,
    flashAt: 3600,
    sounds: [
      { at: 0, name: "diceThrow", gain: 0.35, rate: 1.6 },
      { at: 900, name: "diceClack", gain: 0.45, rate: 1.8 },
      { at: 1500, name: "diceClack", gain: 0.45, rate: 2 },
      { at: 2100, name: "diceClack", gain: 0.45, rate: 2.2 },
      { at: 2400, name: "laser", gain: 0.25, rate: 2.4 },
      { at: 3600, name: "sustain", gain: 0.5, rate: 0.9 },
    ],
  },
  // Odlynn Myrr - Operation Archon (RULES.md 62.25): the board dawns gold over Mecatol Rex, where
  // the Galactic Council's senate ring of voting pillars rises; six extra pillars (the six
  // additional votes) climb higher and blaze; at the flash the council seal - a hexagonal gavel
  // of the Tribunii - slams down, a shockwave rolls out and trade goods and command tokens ring
  // outward from the chamber. Sound: a low council hum, six rising chimes, the gavel's heavy
  // impact and the clatter of tokens.
  keleresheroodlynn: {
    dim: 0.4,
    sweep: "dawn",
    area: { self: true, kinds: ["keleres_archon"] },
    target: "mecatol",
    mark: "archon",
    tone: "255 205 105",
    ms: 5800,
    flashAt: 3300,
    quake: [{ at: 3300, px: 4, ms: 450 }],
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.3, rate: 0.6 },
      { at: 900, name: "sustain", gain: 0.3, rate: 1.4 },
      { at: 1300, name: "sustain", gain: 0.3, rate: 1.6 },
      { at: 1700, name: "sustain", gain: 0.3, rate: 1.8 },
      { at: 3300, name: "impact", gain: 0.7, rate: 0.55 },
      { at: 3350, name: "armorHit", gain: 0.5, rate: 0.7 },
      { at: 3900, name: "diceThrow", gain: 0.35, rate: 1.3 },
    ],
  },
  // Lyra Keen - Entity 4X41A "Apollo" (RULES.md 62.27, T-0162; the battle version is
  // `HERO_BATTLE_FX`): over the system where the galvanized unit fell the two Seraphs (Helios and
  // Hyperion, "hovering guardians of ragged metal", factionLore.ts) rise out of the dark, their
  // eyes light, and a lance goes to every rival piece the dice destroyed (the note's `lost`); each
  // comes apart in burning shards (cardLore.ts crisis). Shared glyph `seraphs`; the phoenix is gone
  // (T-0043). Sound: a low hum as they rise, the dice, one lance per pair of kills, a heavy break.
  bastionhero: {
    dim: 0.45,
    area: { self: true, kinds: ["bastion_apollo"] },
    target: "active",
    mark: "seraphs",
    tone: "255 196 84",
    ms: 5200,
    // 12-beat clock at 5.2 s: lances from beat 3.6 (1560 ms), the first piece breaks at 4.2.
    quake: [{ at: 1850, px: 3, ms: 500 }],
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.45, rate: 0.6 },
      { at: 1100, name: "diceClack", gain: 0.35, rate: 1.4 },
      { at: 1560, name: "laser", gain: 0.4, rate: 1.1 },
      { at: 1850, name: "explosionHeavy", gain: 0.55, rate: 0.65 },
      { at: 1950, name: "laser", gain: 0.4, rate: 1.2 },
      { at: 3800, name: "warSunEnter", gain: 0.25, rate: 0.45 },
    ],
  },
  // Homesick Phantom - Fragment Reality. Its Codex IV preview "A Tall Stranger" (`redcreusshero`)
  // is left out until the Liberation of Ordian mode exists (T-0072).
  crimsonhero: { ...FRAGMENT_REALITY },
  // Director Nel - Signal Intrusion (RULES.md 62.29): the whole board fills with static, a
  // corrupted carrier wave rolls across; over the Ral Nel home and every system with their units
  // signal bars spike, glitch slices tear the tile and data packets stream back in - the pass
  // marker, the passed player's dead flat carrier trace, is eaten by the noise and at the flash
  // jolts back to life - a sharp beat, then a strong green wave spreading out to both ends - and
  // the empty signal bars fill: passed, then back in (T-0133).
  // Signal intrusion is Ral Nel's own tech (te_factions.json:308), the card says "no longer be
  // passed" (T-0043). Sound: modem-like chirps (reversed power-down + sustain blips), a rising
  // hum, the carrier coming back.
  ralnelhero: {
    dim: 0.5,
    sweep: "static",
    area: { self: true, kinds: ["ralnel_signal"] },
    target: "units",
    mark: "signal",
    tone: RALNEL_TONE,
    ms: 5600,
    flashAt: 3000,
    quake: [{ at: 3000, px: 3, ms: 450 }],
    sounds: [
      { at: 0, name: "mechPowerDown", gain: 0.4, rate: 1.4, reverse: true },
      { at: 420, name: "sustain", gain: 0.3, rate: 2.4 },
      { at: 560, name: "sustain", gain: 0.3, rate: 1.7 },
      { at: 700, name: "sustain", gain: 0.3, rate: 2.8 },
      { at: 1200, name: "warSunEnter", gain: 0.35, rate: 1.6 },
      { at: 3000, name: "armorHit", gain: 0.5, rate: 1.4 },
      { at: 3050, name: "explosion", gain: 0.45, rate: 1.3 },
      { at: 3500, name: "fleetEnter", gain: 0.35, rate: 1.5 },
    ],
  },
  // Ta Zern - Wave Function Collapse (RULES.md 62.26): the board sinks into deep water (mist); over
  // every home that loses the technology two wave sources interfere, the card hovers in
  // superposition, the rings collapse into it and at the flash it shatters - shards and bubbles.
  // Sound: a deep sonar hum, a reversed rush as the waves fold, a glassy break, a low aftershock.
  deepwroughthero: {
    dim: 0.58,
    sweep: "mist",
    area: { self: true, kinds: ["deepwroughtwave"] },
    target: "units",
    mark: "wavefunction",
    tone: "70 220 215",
    ms: 6600,
    flashAt: 3200,
    quake: [{ at: 3200, px: 4, ms: 600 }],
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.5, rate: 0.4 },
      { at: 900, name: "sustain", gain: 0.3, rate: 0.5 },
      { at: 1700, name: "explosionHeavy", gain: 0.5, rate: 0.5, reverse: true, endIn: 1500 },
      { at: 3200, name: "armorHit", gain: 0.55, rate: 1.6 },
      { at: 3260, name: "explosionHeavy", gain: 0.5, rate: 0.55 },
      { at: 4300, name: "warSunEnter", gain: 0.3, rate: 0.35 },
    ],
  },
};

/**
 * Efekty RELIKTÓW na planszy (bez sceny portretu — od razu mapa). Klucz = id reliktu.
 * Stellar Converter: inny styl niż Nova Seed (gorąca supernowa gwiazdy) — zimna, „techniczna”
 * energia: okręty z BOMBARDMENT ładują się, wiązki zbiegają się na planecie w sąsiednim systemie,
 * siatka pola otula planetę i ją ściska („concentrated”), skorupa pęka i planeta rozpada się
 * w pierścień odłamków („scattered”); pod błyskiem pojawia się żeton zniszczonej planety.
 */
export const RELIC_BOARD_FX: Record<string, HeroFxRecipe> = {
  stellarconverter: {
    dim: 0.6,
    target: "destroyed",
    mark: "converter",
    tone: "120 205 255",
    ms: 8200,
    flashAt: 3400,
    revealAt: 3450,
    quake: [
      { at: 2600, px: 2, ms: 800 },
      { at: 3400, px: 9, ms: 1000 },
    ],
    sounds: [
      { at: 0, name: "warSunEnter", gain: 0.55, rate: 1.35 },
      { at: 500, name: "assaultCannon", gain: 0.75, rate: 0.75 },
      { at: 1450, name: "sunfire", gain: 0.7, rate: 0.8 },
      { at: 1600, name: "laser", gain: 0.45, rate: 0.6 },
      { at: 2000, name: "explosionHeavy", gain: 0.8, rate: 0.7, reverse: true, endIn: 1400 },
      { at: 3400, name: "explosionHeavy", gain: 1, rate: 0.62 },
      { at: 3440, name: "groundBlast", gain: 0.9, rate: 0.55 },
      { at: 3700, name: "explosionHeavy", gain: 0.55, rate: 0.9 },
      { at: 4300, name: "impact", gain: 0.45, rate: 0.6 },
      { at: 4800, name: "impact", gain: 0.35, rate: 0.5 },
    ],
  },
};

/**
 * Creuss wormhole token placed or moved (Wormhole Generator, Creuss IFF, Icarus Drive) or the
 * Hil Colish carrying its delta wormhole to another system — a short
 * board effect for everybody, no portrait: a vortex in the token's colour opens in the new
 * system (and, when moved, the old one collapses). Key = token id (`assets/data/tokens`).
 */
const portal = (tone: string): HeroFxRecipe => ({
  dim: 0.18,
  target: "token",
  mark: "portal",
  tone,
  ms: 2800,
  area: { self: true, kinds: ["gain"] },
  sounds: [
    { at: 0, name: "warSunEnter", gain: 0.45, rate: 0.85 },
    { at: 650, name: "laser", gain: 0.25, rate: 0.5 },
    { at: 1150, name: "arrive", gain: 0.4, rate: 0.8 },
  ],
});
export const TOKEN_BOARD_FX: Record<string, HeroFxRecipe> = {
  creussalpha: portal("255 150 70"),
  creussbeta: portal("80 185 255"),
  creussgamma: portal("200 120 255"),
  // Hil Colish's delta wormhole moving with the flagship (`unit_wormhole` facts).
  whdelta: portal("80 235 205"),
};

/**
 * Empyrean Void Tether placed / moved onto a border (RULES.md 62.20) — no portrait: a seam of
 * darkness is drawn along the shared edge, chains of void lock it, both systems recoil from it
 * (other players no longer treat them as adjacent); a moved tether's old seam dissolves.
 */
export const TETHER_BOARD_FX: HeroFxRecipe = {
  dim: 0.22,
  target: "border",
  mark: "tether",
  tone: "170 110 255",
  ms: 3400,
  area: { self: true, kinds: ["gain"] },
  sounds: [
    { at: 0, name: "laser", gain: 0.3, rate: 0.35 },
    { at: 700, name: "warSunEnter", gain: 0.35, rate: 0.6 },
    { at: 1350, name: "armorHit", gain: 0.55, rate: 0.55 },
    { at: 1420, name: "impact", gain: 0.4, rate: 0.5 },
  ],
};

const GROUND = new Set(["gf", "mf"]);
const DEFENSE = new Set(["pd", "mf"]);
const DOCK = "sd";
const MECATOL_SYSTEM_IDS = new Set(["18", "112"]);
/** Kafel „Nova Seed” (supernowa Muaat, `assets/systems/81.json`) — jeden w grze. */
const NOVA_SEED_SYSTEM_ID = "81";
/** Odległość środków sąsiednich kafli (rozstaw siatki: 260 poziomo, 300 pionowo). */
const NEIGHBOR_DISTANCE = 300;

/** Jednostki gracza w kafelku (klucz `unitsByFaction` = frakcja; zapasowo kolor). */
function unitsOf(tile: Tile, keys: string[]) {
  const pick = (m: Record<string, { entityId: string; count: number }[]>) =>
    keys.flatMap((k) => m[k] ?? []);
  const space = pick(tile.unitsByFaction);
  const planets = Object.values(tile.planets).flatMap((p) => pick(p.unitsByFaction ?? {}));
  return { space, planets };
}

/** Właściciel efektu: frakcja/kolor (klucze jednostek), planety z karty i miejsca działania. */
export type FxOwner = {
  faction: string | null;
  color: string | null;
  planets?: string[];
  areas?: HeroArea[];
  /** Tiles the moment swapped (target "swapped"). */
  replaced?: ReplacedTile[];
};

/** Pozycje systemów, w których dzieje się efekt. */
export function fxTargets(
  recipe: HeroFxRecipe,
  tiles: Tile[],
  owner: FxOwner,
  activeSystem: string | null,
): string[] {
  const keys = [owner.faction, owner.color].filter((k): k is string => !!k);
  const pick = (test: (t: Tile) => boolean) => tiles.filter(test).map((t) => t.position);
  const has = (units: { entityId: string; count: number }[], ids: Set<string>) =>
    units.some((u) => ids.has(u.entityId) && u.count > 0);
  // The payer's note gives their home, not the archive. Keep the two addresses distinct.
  if (recipe.mark === "visionaria" && owner.areas?.length === 1) {
    const [home] = fxTargets(recipe, tiles, { ...owner, areas: [] }, null);
    const payer = owner.areas[0].position;
    return home ? [home, payer] : [payer];
  }
  if (recipe.area && owner.areas?.length) {
    const { self, kinds } = recipe.area;
    // The moment's own order wins (the first area is the main system: the chronometer's system,
    // the combat, the destroyed planet), so the first mark and the flash land where it happened.
    const wanted: string[] = [];
    for (const area of owner.areas) {
      if (area.self !== self || !kinds.includes(area.kind)) continue;
      if (!wanted.includes(area.position)) wanted.push(area.position);
    }
    const hit = wanted.filter((position) => tiles.some((t) => t.position === position));
    if (hit.length > 0) return hit;
  }
  switch (recipe.target) {
    case "mecatol":
      return pick((t) => MECATOL_SYSTEM_IDS.has(t.systemId)).slice(0, 1);
    case "nova":
      return pick((t) => t.systemId === NOVA_SEED_SYSTEM_ID).slice(0, 1);
    case "planet": {
      const planets = new Set(owner.planets ?? []);
      return pick((t) => Object.keys(t.planets).some((p) => planets.has(p)));
    }
    case "swapped": {
      const swapped = new Set((owner.replaced ?? []).map((r) => r.position));
      return pick((t) => swapped.has(t.position));
    }
    case "border":
    case "token": {
      const opened = new Set(
        (owner.areas ?? []).filter((a) => a.kind === "gain").map((a) => a.position),
      );
      return pick((t) => opened.has(t.position));
    }
    case "destroyed": {
      const planets = new Set(owner.planets ?? []);
      return pick((t) => (t.destroyedPlanets ?? []).some((p) => planets.has(p)));
    }
    case "docks": {
      const docks = new Set([DOCK]);
      return pick((t) => {
        const u = unitsOf(t, keys);
        return has(u.space, docks) || has(u.planets, docks);
      });
    }
    case "home": {
      // The owner's home system: a planet of the tile is the faction's homeworld (planet data).
      const home = pick((t) =>
        getPlanetsByTileId(t.systemId).some((p) => !!owner.faction && p.factionHomeworld === owner.faction),
      ).slice(0, 1);
      return home.length > 0 ? home : fxTargets({ ...recipe, target: "units" }, tiles, owner, null).slice(0, 1);
    }
    case "active":
      if (activeSystem && tiles.some((t) => t.position === activeSystem)) return [activeSystem];
      return fxTargets({ ...recipe, target: "units" }, tiles, owner, null);
    case "ground":
      return pick((t) => has(unitsOf(t, keys).planets, GROUND));
    case "defense":
      return pick((t) => has(unitsOf(t, keys).planets, DEFENSE));
    case "ships":
      return pick((t) => unitsOf(t, keys).space.some((u) => !GROUND.has(u.entityId) && u.count > 0));
    case "units":
      return pick((t) => {
        const u = unitsOf(t, keys);
        return [...u.space, ...u.planets].some((x) => x.count > 0);
      });
  }
}

/**
 * Kafle sąsiednie (geometrycznie) do systemu — strefa „in or adjacent” Dimensional Anchor.
 * Tylko do wizualizacji: hiperlinie i wormhole liczy silnik, tu wystarcza siatka heksów.
 */
export function neighborTiles(tiles: Tile[], center: Tile): Tile[] {
  const { x, y } = center.properties;
  return tiles.filter((t) => {
    if (t.position === center.position) return false;
    const d = Math.hypot(t.properties.x - x, t.properties.y - y);
    return d > NEIGHBOR_DISTANCE * 0.8 && d < NEIGHBOR_DISTANCE * 1.15;
  });
}

export type HeroFxRun = {
  id: number;
  heroId: string;
  recipe: HeroFxRecipe;
  faction: string | null;
  color: string | null;
  /** Kafle wymienione przez bohatera (odsłaniane w `recipe.revealAt`). */
  replaced?: ReplacedTile[];
  /** Planets the effect is about: a hero's card target, a signature's note (RULES.md 64.5). The
   *  mark of a system that holds one of them is drawn on the planet, not between the planets. */
  planets?: string[];
  /** What the signature's notes say was placed (RULES.md 64.5), per planet (or the system); a
   *  mark without an entry keeps the glyph's default specimen. */
  units?: SignatureUnits[];
  /** The player a signature took a piece from (RULES.md 64.5), resolved from the feed: the rival
   *  infantry sprite for Indoctrination. Absent = an old entry, the mark keeps its guess. */
  victim?: { faction: string | null; color: string | null } | null;
  /** A hero's units really placed, per planet (Yin's infantry, Xxcha's PDS/mechs): the mark
   *  draws that many sprites instead of counting the board; absent = an old entry. */
  heroUnits?: Record<string, number>;
  /** The ships a hero really moved, base types with counts (L1Z1X's Helmsman): the mark draws
   *  those sprites instead of the owner's ships already standing in the system; absent = an old
   *  entry. */
  heroShips?: Record<string, number>;
  /** How many technologies the hero swapped (Rin): the tank shows that many cards; absent = none
   *  swapped (the `tech` facts are as old as the feed), the tank stays empty. */
  heroTechs?: number;
  /** The Blade's Orchestra: how many plot cards turned face up (`plot_revealed`); absent = none. */
  plots?: number;
  /** Resolved branch of a multi-choice effect, never rendered as text. */
  detail?: string;
  /** Units a board moment destroyed (Sundered, Neural Parasite). */
  lost?: Record<string, number> | null;
  /** Miejsca działania bohatera (fakty `area`). */
  areas?: HeroArea[];
};

/** The sounds of a run: one landing for each pod that really comes down (an old entry: each place). */
export function runSounds(
  run: Pick<HeroFxRun, "recipe" | "heroUnits" | "planets" | "areas">,
): HeroFxSound[] {
  const landed = run.heroUnits
    ? Object.values(run.heroUnits).reduce((sum, n) => sum + Math.max(0, n), 0)
    : Math.max(1, (run.planets?.length ? run.planets : run.areas)?.length ?? 1);
  return (run.recipe.sounds ?? []).filter((s) => s.pod === undefined || s.pod < landed);
}

type HeroFxStore = {
  run: HeroFxRun | null;
  /** Pozycja -> kafel sprzed wymiany: `MapTile` rysuje go, póki efekt go nie odsłoni. */
  covers: Record<string, string>;
  /**
   * Planety, których żeton zniszczenia czeka pod efektem (Stellar Converter): mapa go nie
   * rysuje, póki efekt nie odsłoni go w `recipe.revealAt`.
   */
  veiledPlanets: Record<string, true>;
  setVeiledPlanets: (planets: Record<string, true>) => void;
  unveilPlanet: (planet: string) => void;
  /**
   * Systems whose Prototype War Sun II supernova signature has not played yet (queued, or kept
   * until the battle window closes): the map keeps their lasting supernova look back until then.
   */
  heldSupernovas: Record<string, true>;
  setHeldSupernovas: (positions: Record<string, true>) => void;
  /** Kolejka momentów (scena bohatera itd.) niepusta - inne sceny (relikt) czekają na koniec. */
  stageBusy: boolean;
  setStageBusy: (busy: boolean) => void;
  play: (run: Omit<HeroFxRun, "id">) => void;
  stop: () => void;
  setCovers: (covers: Record<string, string>) => void;
  uncover: (position: string) => void;
};

const sameKeys = (a: Record<string, true>, b: Record<string, true>) => {
  const ka = Object.keys(a);
  return ka.length === Object.keys(b).length && ka.every((k) => k in b);
};

/** Bieżący efekt na planszy (jeden naraz) — uruchamia `KeyMomentStage`, rysuje warstwa mapy. */
export const useHeroFx = create<HeroFxStore>((set) => ({
  run: null,
  covers: {},
  veiledPlanets: {},
  setVeiledPlanets: (veiledPlanets) => set({ veiledPlanets }),
  unveilPlanet: (planet) =>
    set((s) => {
      if (!(planet in s.veiledPlanets)) return s;
      const rest = { ...s.veiledPlanets };
      delete rest[planet];
      return { veiledPlanets: rest };
    }),
  heldSupernovas: {},
  setHeldSupernovas: (heldSupernovas) =>
    set((s) => (sameKeys(s.heldSupernovas, heldSupernovas) ? s : { heldSupernovas })),
  stageBusy: false,
  setStageBusy: (stageBusy) => set((s) => (s.stageBusy === stageBusy ? s : { stageBusy })),
  play: (run) => set({ run: { ...run, id: Date.now() } }),
  stop: () => set({ run: null }),
  setCovers: (covers) => set({ covers }),
  uncover: (position) =>
    set((s) => {
      if (!(position in s.covers)) return s;
      const rest = { ...s.covers };
      delete rest[position];
      return { covers: rest };
    }),
}));

/** Zasłony kafli dla kolejki momentów: każdy czekający bohater z wymianą kafla. */
export function coversForQueue(queue: { kind: string; replaced?: ReplacedTile[] }[]) {
  const covers: Record<string, string> = {};
  for (const m of queue) for (const r of m.replaced ?? []) covers[r.position] ??= r.from;
  return covers;
}

/**
 * Systems of the Prototype War Sun II supernova moments that have not played yet: every waiting
 * one, but not the one on the board now (`playing`), whose glyph settles into the lasting look.
 */
export function heldSupernovasFor(
  waiting: { kind: string; ability?: string; positions?: string[] }[],
  playing: { kind: string; ability?: string } | null,
) {
  const held: Record<string, true> = {};
  for (const m of waiting) {
    if (m === playing || m.kind !== "signature" || m.ability !== PWS2_SUPERNOVA) continue;
    for (const position of m.positions ?? []) held[position] = true;
  }
  return held;
}

/** Planety zniszczone w czekających momentach Stellar Converter (żeton czeka na wybuch). */
export function veiledPlanetsForQueue(queue: { kind: string; planet?: string }[]) {
  const veiled: Record<string, true> = {};
  for (const m of queue) if (m.kind === "converter" && m.planet) veiled[m.planet] = true;
  return veiled;
}
