/**
 * Everything `/dev/fx` can play, read from the recipe tables themselves: a new signature, hero,
 * token or relic effect appears here without a change (`DevFxPage.test.tsx` checks every key).
 * This file only adds WHERE an effect happens on the excerpt board when the default spot is wrong.
 */
import {
  CRIMSON_BOARD_FX,
  DIVE_BOARD_FX,
  ENCORE_BOARD_FX,
  HERO_BOARD_FX,
  OBSIDIAN_BOARD_FX,
  RALNEL_BOARD_FX,
  RELIC_BOARD_FX,
  TETHER_BOARD_FX,
  TIDE_BOARD_FX,
  TOKEN_BOARD_FX,
  type HeroFxRecipe,
  type HeroFxRun,
} from "@/domains/game-shell/components/KeyMoments/heroBoardFx";
import {
  HERO_BATTLE_FX,
  heroMapUnits,
} from "@/domains/game-shell/components/KeyMoments/heroBattleFx";
import type { HeroArea, SignatureUnits } from "@/domains/game-shell/components/KeyMoments/keyMoments";
import {
  SIGNATURE_FX,
  MAXIMUM_RETURN,
  MAXIMUM_REPAIR,
  isBattleRecipe,
  type SignatureRecipe,
  type SignatureTier,
} from "@/domains/game-shell/components/KeyMoments/signatureFx";
import { getAbility } from "@/entities/lookup/abilities";
import { getPromissoryNoteData } from "@/entities/lookup/promissoryNotes";
import { WEAPONS, type Weapon } from "@/domains/battle/SignatureShot";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { getLeaderById } from "@/entities/lookup/leaders";
import { getPlanetsByTileId } from "@/entities/lookup/planets";
import { getRelicData } from "@/entities/lookup/relics";
import { getTechData } from "@/entities/lookup/tech";
import { getUnitData } from "@/entities/lookup/units";
import { wormholeTokenName } from "@/entities/lookup/wormholeTokens";
import { RIVAL_COLOR, SPOT, homeSystemOf, type FxScene } from "./DevFxPage.board";

export type FxKind = "signature" | "hero" | "token" | "moment" | "relic" | "volley";

export type FxEntry = {
  /** `<kind>:<key of the recipe table>` - the `?fx=` value. */
  id: string;
  kind: FxKind;
  name: string;
  /** Rules text of the component, from the card data. */
  text: string;
  faction: string;
  tier: SignatureTier | null;
  recipe: SignatureRecipe | { weapon: Weapon; mark: Weapon; ms: number };
  surface: "map" | "battle" | "card";
  scene: FxScene;
  /** What the stage passes to `useHeroFx.play` besides the recipe and the owner. */
  /** The moment also has a portrait scene the page can show (`?scene=1`). */
  portrait?: "obsidian";
  run: Pick<
    HeroFxRun,
    | "heroId"
    | "areas"
    | "planets"
    | "replaced"
    | "heroUnits"
    | "heroShips"
    | "heroTechs"
    | "victim"
    | "plots"
  > & {
    units?: SignatureUnits[];
    hitShip?: string;
    detail?: string;
    /** Units an in-battle signature destroyed or captured (Exotrireme II, Devour). */
    lost?: Record<string, number>;
  };
  /** Positions the close camera frames; empty = the whole excerpt. */
  focus: string[];
};

/** Factions whose own id differs from the owner id of a component. */
const FACTION_ALIAS: Record<string, string> = { keleres: "keleresm" };

type Component = { name: string; text: string; faction: string };

/** Name, rules text and faction of a component id (`abilities:star_forge`). */
export function componentOf(id: string): Component {
  const [type, key] = [id.slice(0, id.indexOf(":")), id.slice(id.indexOf(":") + 1)];
  const join = (...parts: (string | null | undefined)[]) => parts.filter(Boolean).join(" ");
  let found: Partial<Component> = {};
  if (type === "abilities") {
    const a = getAbility(key);
    found = { name: a?.name, faction: a?.faction, text: join(a?.permanentEffect, a?.window, a?.windowEffect) };
  } else if (type === "technologies") {
    const tech = getTechData(key);
    found = { name: tech?.name, faction: tech?.faction, text: tech?.text };
  } else if (type === "units") {
    const u = getUnitData(key);
    found = { name: u?.name, faction: u?.faction, text: u?.ability };
  } else if (type === "breakthroughs") {
    found = getBreakthroughData(key) ?? {};
  } else if (type === "promissory_notes") {
    found = getPromissoryNoteData(key, {})?.noteData ?? {};
  } else if (type === "relics") {
    found = getRelicData(key) ?? {};
  } else if (type === "leaders") {
    const l = getLeaderById(key);
    found = { name: l?.name, faction: l?.faction, text: join(l?.abilityWindow, l?.abilityText) };
  }
  const faction = found.faction ?? "";
  return {
    name: found.name ?? key,
    text: found.text ?? "",
    faction: FACTION_ALIAS[faction] ?? faction,
  };
}

type Placement = {
  hitShip?: string;
  detail?: string;
  scene?: FxScene;
  areas?: HeroArea[];
  planets?: string[];
  /** What the note says was placed (RULES.md 64.5); absent = the glyph's default specimen. */
  units?: SignatureUnits[];
  /** What the note says was destroyed or captured (RULES.md 64.5) and whose pieces they were. */
  lost?: Record<string, number>;
  victim?: { faction: string | null; color: string | null } | null;
  /** The units a hero really placed, per planet (Yin's infantry, Xxcha's PDS/mechs, RULES.md 64.4). */
  heroUnits?: Record<string, number>;
  /** The ships a hero really moved (L1Z1X's Helmsman, RULES.md 64.4). */
  heroShips?: Record<string, number>;
  /** How many technologies a hero swapped (Rin, RULES.md 64.4). */
  heroTechs?: number;
  replaced?: HeroFxRun["replaced"];
  /** How many plot cards the moment revealed (The Blade's Orchestra). */
  plots?: number;
  portrait?: FxEntry["portrait"];
  focus?: string[];
};

const at = (kind: HeroArea["kind"], ...positions: string[]): HeroArea[] =>
  positions.map((position) => ({ position, self: true, kind }));

/** Signatures that do not resolve in a mixed two-planet system, and the planets they are about. */
const SIGNATURE_PLACE: Record<string, Placement> = {
  "abilities:edict": { victim: { faction: "sol", color: RIVAL_COLOR } },
  "units:nomad_flagship": { areas: [...at("gain", SPOT.stage), ...at("loss", SPOT.empty)] },
  "units:nomad_flagship2": { areas: [...at("gain", SPOT.stage), ...at("loss", SPOT.empty)] },
  "breakthroughs:keleresbt": { areas: at("gain", SPOT.mecatol) },
  "technologies:lgf": { areas: at("gain", SPOT.mecatol), planets: ["mr"] },
  "relics:thesilverflame": { detail: "rolled 7" },
  "relics:shard": { victim: { faction: "sol", color: RIVAL_COLOR } },
  "breakthroughs:yinbt": { detail: "alliance: The Barony of Letnev (Rear Admiral Farran)" },
  "breakthroughs:letnevbt": { units: [{ planet: null, units: { dreadnought: 1 } }] },
  "breakthroughs:muaatbt": { scene: { avernus: true }, areas: at("gain", SPOT.empty), planets: ["avernus"] },
  "promissory_notes:terraform": { planets: ["meer"] },
  "units:mahact_mech": { victim: { faction: "sol", color: RIVAL_COLOR } },
  "abilities:devotion": {
    units: [{ planet: null, units: { cruiser: 1 } }],
    victim: { faction: "sol", color: RIVAL_COLOR },
    hitShip: "dreadnought",
  },
  "abilities:star_forge": { units: [{ planet: null, units: { fighter: 2 } }] },
  "abilities:orbital_drop": { planets: ["arinam"], units: [{ planet: "arinam", units: { infantry: 2 } }] },
  "abilities:assimilate": { planets: ["arinam"] },
  "abilities:indoctrination": {
    planets: ["meer"],
    units: [{ planet: "meer", units: { infantry: 1 } }],
    victim: { faction: "sol", color: RIVAL_COLOR },
  },
  "abilities:awaken": {
    planets: ["arinam", "meer"],
    units: [
      { planet: "arinam", units: { pds: 1 } },
      { planet: "meer", units: { pds: 1 } },
    ],
  },
  "abilities:mitosis": { planets: ["arinam"], units: [{ planet: "arinam", units: { infantry: 1 } }] },
  "abilities:liberate": { planets: ["arinam"], units: [{ planet: "arinam", units: { infantry: 1 } }] },
  "abilities:peace_accords": { planets: ["arinam"] },
  "breakthroughs:saarbt": { planets: ["arinam"] },
  "units:empyrean_mech": {
    planets: ["arinam"],
    victim: { faction: "sol", color: RIVAL_COLOR },
  },
  "abilities:reclamation": {
    areas: at("gain", SPOT.mecatol),
    planets: ["mr"],
    units: [{ planet: "mr", units: { pds: 1, spacedock: 1 } }],
  },
  "abilities:foresight": {
    areas: at("gain", SPOT.asteroids),
    units: [{ planet: null, units: { destroyer: 2 } }],
  },
  "abilities:plotsplots": { areas: at("gain", SPOT.rivalHome) },
  "technologies:mi": {
    areas: at("gain", SPOT.rivalHome),
    victim: { faction: "sol", color: RIVAL_COLOR },
  },
  "technologies:pm": { areas: at("gain", SPOT.home) },
  // Vortex: the note's `lost` (the captured type) reaches the map mark as `units`
  // (`signatureMapUnits`, T-0147); the ghost wears the victim's colour.
  "technologies:vtx": {
    units: [{ planet: null, units: { destroyer: 1 } }],
    lost: { destroyer: 1 },
    victim: { faction: "sol", color: RIVAL_COLOR },
  },
  // The battle signatures that name the ships they take (RULES.md 64.5). Ambush: two cruisers
  // by default (`?units=destroyer:2` for the other option); the enemy side is a mock rival.
  "abilities:ambush": { units: [{ planet: null, units: { cruiser: 2 } }] },
  "technologies:exo2": {
    lost: { cruiser: 1, destroyer: 1 },
    victim: { faction: "sol", color: RIVAL_COLOR },
  },
  "abilities:technological_singularity": {
    lost: { destroyer: 1 },
    victim: { faction: "sol", color: RIVAL_COLOR },
  },
  "abilities:devour": {
    lost: { destroyer: 1 },
    victim: { faction: "sol", color: RIVAL_COLOR },
  },
};

/** Hero areas other than "the middle system" (the facts the engine sends with each hero). */
const HERO_PLACE: Record<string, Placement> = {
  arborechero: { areas: at("gain", SPOT.stage, SPOT.home) },
  solhero: { areas: at("token_removed", SPOT.stage, SPOT.asteroids) },
  // Xxekir Grom places up to 4 PDS/mechs; the excerpt stage has two planets (`?units=` rerolls
  // the split, `?units` is planet:count for a hero that places units).
  "xxchahero-te": {
    scene: { resolution: "defense" },
    areas: at("gain", SPOT.stage),
    focus: [SPOT.stage],
    planets: ["arinam", "meer"],
    heroUnits: { arinam: 2, meer: 2 },
  },
  // Helix Protocol: the ships that really moved, types/counts from the note (RULES.md 64.4).
  argenthero: {
    areas: at("gain", SPOT.stage, SPOT.asteroids),
    heroShips: { carrier: 1, destroyer: 2, fighter: 2 },
  },
  // The card: up to 3 infantry, non-home planets only (`?units=mr:3` for another choice).
  yinhero: {
    areas: at("gain", SPOT.stage, SPOT.mecatol),
    planets: ["arinam", "mr"],
    heroUnits: { arinam: 1, mr: 2 },
  },
  // Genetic Memory: a typical mid-game swap of four technologies (one card each in the tank).
  jolnarhero: { heroTechs: 4, focus: [SPOT.home] },
  l1z1xhero: {
    areas: at("gain", SPOT.stage),
    heroShips: { flagship: 1, dreadnought: 2 },
  },
  // Armageddon Relay destroys the rival's infantry and fighters in the chosen system.
  saarhero: {
    areas: [{ position: SPOT.stage, self: false, kind: "loss" }],
    lost: { infantry: 2, fighter: 2 },
    victim: { faction: "sol", color: RIVAL_COLOR },
  },
  // Apollo rolls at every rival unit in the destroyed galvanized unit's system.
  bastionhero: {
    areas: at("bastion_apollo", SPOT.stage),
    lost: { infantry: 2, destroyer: 2, pds: 1 },
    victim: { faction: "sol", color: RIVAL_COLOR },
  },
  // Sleeper Cell salvages the rival's wrecks in the combat system. The real note (combat start)
  // takes no ship yet: the empty berth; `?units=destroyer,cruiser` previews the plate sets.
  mentakhero: {
    areas: at("gain", SPOT.stage),
    victim: { faction: "sol", color: RIVAL_COLOR },
  },
  titanshero: { scene: { stage: "55" }, planets: ["elysium"] },
  ghosthero: {
    replaced: [
      { position: SPOT.stage, from: "26" },
      { position: SPOT.wormhole, from: "37" },
    ],
  },
  muaathero: { scene: { stage: "81" }, replaced: [{ position: SPOT.stage, from: "46" }] },
  empyreanhero: {
    areas: [...at("frontier", SPOT.asteroids, SPOT.empty), ...at("explore", SPOT.asteroids)],
  },
  yssarilhero: { areas: at("kyver", SPOT.rivalHome) },
  mahacthero: {
    scene: { benediction: true },
    areas: [...at("benediction_origin", SPOT.wormhole), ...at("benediction", SPOT.stage)],
    victim: { faction: "sol", color: RIVAL_COLOR },
  },
  nekrohero: { areas: at("nekro_devour", SPOT.stage), planets: ["arinam"] },
  nomadhero: {
    areas: [...at("time_warp", SPOT.stage), ...at("time_warp_token", SPOT.asteroids, SPOT.home)],
  },
  keleresherokuuasi: { areas: at("keleres_overwing", SPOT.stage) },
  keleresheroharka: { areas: at("keleres_covenant", SPOT.home) },
  keleresheroodlynn: { areas: at("keleres_archon", SPOT.mecatol) },
  deepwroughthero: { areas: at("deepwroughtwave", SPOT.rivalHome) },
  crimsonhero: { areas: at("crimson_fragment", SPOT.stage) },
  ralnelhero: { areas: at("ralnel_signal", SPOT.home, SPOT.stage) },
  firmamenthero: { areas: at("firmament_coil", SPOT.rivalHome) },
  obsidianhero: { areas: at("obsidian_eternity", SPOT.home) },
};

function signatureEntries(): FxEntry[] {
  const entries = { ...SIGNATURE_FX, "breakthroughs:naazbt:return": MAXIMUM_RETURN, "breakthroughs:naazbt:repair": MAXIMUM_REPAIR };
  return Object.entries(entries).map(([id, { tier, recipe }]) => {
    const key = id.split(":").slice(0, 2).join(":");
    const battle = isBattleRecipe(recipe);
    const place = SIGNATURE_PLACE[key] ?? {};
    const areas = place.areas ?? at("gain", SPOT.stage);
    const component = componentOf(key);
    return {
      id: `signature:${id}`,
      kind: key.startsWith("relics:") ? "relic" as const : "signature" as const,
      ...component,
      name: id.endsWith(":return") ? `${component.name} · Return` : id.endsWith(":repair") ? "Eidolon Maximum · Repair" : component.name,
      tier,
      recipe,
      surface: "card" in recipe ? "card" as const : battle ? ("battle" as const) : ("map" as const),
      scene: place.scene ?? {},
      run: {
        heroId: key,
        areas,
        planets: place.planets,
        units: place.units,
        hitShip: place.hitShip,
        detail: place.detail,
        lost: place.lost,
        victim: place.victim,
      },
      focus: areas.map((a) => a.position),
    };
  });
}

/**
 * The battle-window version of a map signature that can also resolve in a combat (Watcher cancels a
 * card played in a battle, T-0135): the same glyph over the mock battle field.
 */
function signatureBattleEntries(): FxEntry[] {
  return Object.entries(SIGNATURE_FX).flatMap(([key, { tier, battle }]) => {
    if (!battle) return [];
    const { victim } = SIGNATURE_PLACE[key] ?? {};
    return [
      {
        id: `signature:${key}:battle`,
        kind: "signature" as const,
        ...componentOf(key),
        tier,
        recipe: battle,
        surface: "battle" as const,
        scene: {},
        run: { heroId: key, victim },
        focus: [],
      },
    ];
  });
}

function heroEntries(): FxEntry[] {
  return Object.entries(HERO_BOARD_FX).map(([key, recipe]) => {
    const { scene = {}, ...place } = HERO_PLACE[key] ?? {};
    return {
      id: `hero:${key}`,
      kind: "hero" as const,
      ...componentOf(`leaders:${key}`),
      tier: null,
      recipe,
      surface: "map" as const,
      scene,
      run: {
        heroId: key,
        areas: place.areas,
        planets: place.planets,
        // A combat hero's taken pieces reach its map glyph as `units` (as in the game, T-0162).
        units: place.units ?? heroMapUnits(key, place.lost),
        lost: place.lost,
        victim: place.victim,
        heroUnits: place.heroUnits,
        heroShips: place.heroShips,
        heroTechs: place.heroTechs,
        replaced: place.replaced,
      },
      focus: place.focus ?? (key === "mahacthero" ? [SPOT.wormhole, SPOT.stage] : []),
    };
  });
}

/**
 * The battle-window version of a hero that resolves in a combat (T-0162): the same glyph over the
 * mock battle field, with the note's facts of the map entry (`lost`, `victim`).
 */
function heroBattleEntries(): FxEntry[] {
  return Object.entries(HERO_BATTLE_FX).map(([key, recipe]) => {
    const { lost, victim } = HERO_PLACE[key] ?? {};
    return {
      id: `hero:${key}:battle`,
      kind: "hero" as const,
      ...componentOf(`leaders:${key}`),
      tier: null,
      recipe,
      surface: "battle" as const,
      scene: {},
      run: { heroId: `leaders:${key}`, lost, victim },
      focus: [],
    };
  });
}

type MomentSpec = Placement & {
  key: string;
  kind?: FxKind;
  faction: string;
  name: string;
  text?: string;
  recipe: HeroFxRecipe;
  /** The layer reads the breach stage from here (`breachopen:active`). */
  heroId?: string;
};

function momentEntry(spec: MomentSpec): FxEntry {
  const kind = spec.kind ?? "moment";
  const areas = spec.areas ?? at("gain", SPOT.stage);
  return {
    id: `${kind}:${spec.key}`,
    kind,
    name: spec.name,
    text: spec.text ?? "",
    faction: spec.faction,
    tier: null,
    recipe: spec.recipe,
    surface: "map",
    scene: spec.scene ?? {},
    ...(spec.portrait ? { portrait: spec.portrait } : {}),
    run: {
      heroId: spec.heroId ?? spec.key,
      areas,
      planets: spec.planets,
      units: spec.units,
      lost: spec.lost,
      victim: spec.victim,
      replaced: spec.replaced,
      plots: spec.plots,
    },
    focus: spec.focus ?? areas.map((a) => a.position),
  };
}

const humanize = (key: string) => key.charAt(0).toUpperCase() + key.slice(1);

/** Two-system effects (swap, rally, flight): from -> to, the order the layer expects. */
const CRIMSON_PLACE: Record<string, Placement & { heroId?: string }> = {
  breachopen: { heroId: "breachopen:active" },
  breachignite: { heroId: "breachignite:active" },
  breachquiet: { heroId: "breachquiet:inactive" },
  breachseal: { heroId: "breachseal:inactive" },
  sever: { areas: at("gain", SPOT.wormhole) },
};
const RALNEL_PLACE: Record<string, Placement> = {
  survival: { areas: at("gain", SPOT.asteroids, SPOT.stage) },
};
const OBSIDIAN_PLACE: Record<string, Placement> = {
  // Two puppets (the empty system stands in for a second rival home) so the one-beat cut shows,
  // and three revealed plots.
  orchestra: {
    areas: at("gain", SPOT.home, SPOT.rivalHome, SPOT.empty),
    replaced: [{ position: SPOT.home, from: homeSystemOf("firmament") }],
    plots: 3,
    portrait: "obsidian",
    focus: [],
  },
};

function momentEntries(): FxEntry[] {
  const planet = getPlanetsByTileId("37")[0]?.id ?? "";
  const sol = { faction: "sol", color: RIVAL_COLOR };
  return [
    momentEntry({
      key: "icon", ...componentOf("breakthroughs:bastionbt"), recipe: ENCORE_BOARD_FX.icon,
      areas: at("gain", SPOT.home, SPOT.mecatol), scene: { resolution: "icon" },
      units: [{ planet: null, units: { dreadnought: 1, destroyer: 2 } }],
    }),
    momentEntry({
      key: "mirrorswap", ...componentOf("leaders:crimsonagent"), recipe: ENCORE_BOARD_FX.mirrorswap,
      areas: at("gain", SPOT.home, SPOT.asteroids), scene: { resolution: "swap" },
      units: [{ planet: null, units: { dreadnought: 1, destroyer: 1 } }],
    }),
    momentEntry({
      key: "sundered", ...componentOf("abilities:sundered"), recipe: ENCORE_BOARD_FX.sundered,
      focus: [SPOT.home, SPOT.stage],
      areas: at("gain", SPOT.home), victim: sol, lost: { cruiser: 1, dreadnought: 1, destroyer: 1 },
    }),
    momentEntry({
      kind: "signature", key: "technologies:subatomic", ...componentOf("technologies:subatomic"),
      recipe: ENCORE_BOARD_FX.subatomic, areas: at("gain", SPOT.home),
      units: [{ planet: null, units: { dreadnought: 1 } }],
    }),
    momentEntry({
      kind: "signature", key: "technologies:parasite-obs", ...componentOf("technologies:parasite-obs"),
      recipe: ENCORE_BOARD_FX.parasite, planets: ["meer"], victim: sol, lost: { infantry: 1 },
      scene: { resolution: "parasite" },
    }),
    momentEntry({
      key: "seethe", faction: "firmament", name: "Seethe", recipe: ENCORE_BOARD_FX.seethe,
      planets: ["meer"], units: [{ planet: "meer", units: { infantry: 2, pds: 1 } }],
      scene: { resolution: "seethe" },
    }),
    momentEntry({
      kind: "signature", key: "technologies:nanomachines", ...componentOf("technologies:nanomachines"),
      recipe: ENCORE_BOARD_FX.nanomachines, areas: at("gain", SPOT.mecatol), planets: ["mr"],
      units: [{ planet: "mr", units: { pds: 1 } }], scene: { resolution: "nano" },
    }),
    momentEntry({
      kind: "signature", key: "breakthroughs:deepwroughtbt", ...componentOf("breakthroughs:deepwroughtbt"),
      recipe: ENCORE_BOARD_FX.visionaria, areas: at("gain", SPOT.rivalHome), victim: sol,
    }),
    ...Object.entries(TOKEN_BOARD_FX).map(([key, recipe]) =>
      momentEntry({
        key,
        kind: "token",
        faction: "ghost",
        name: wormholeTokenName(key),
        recipe,
        areas: [...at("gain", SPOT.asteroids), ...at("loss", SPOT.wormhole)],
      }),
    ),
    momentEntry({
      key: "tether",
      faction: "empyrean",
      name: "Void Tether",
      text: componentOf("breakthroughs:empyreanbt").text,
      recipe: TETHER_BOARD_FX,
      areas: at("gain", SPOT.stage, SPOT.home),
    }),
    momentEntry({
      key: "tide",
      faction: "deepwrought",
      name: "Oceanbound",
      text: componentOf("abilities:oceanbound").text,
      recipe: TIDE_BOARD_FX,
    }),
    momentEntry({
      key: "dive",
      faction: "deepwrought",
      name: "Eanautic",
      text: componentOf("units:deepwrought_mech").text,
      recipe: DIVE_BOARD_FX,
      areas: at("gain", SPOT.stage, SPOT.home),
    }),
    ...Object.entries(CRIMSON_BOARD_FX).map(([key, recipe]) =>
      momentEntry({ key, faction: "crimson", name: humanize(key), recipe, ...CRIMSON_PLACE[key] }),
    ),
    ...Object.entries(RALNEL_BOARD_FX).map(([key, recipe]) =>
      momentEntry({ key, faction: "ralnel", name: humanize(key), recipe, ...RALNEL_PLACE[key] }),
    ),
    ...Object.entries(OBSIDIAN_BOARD_FX).map(([key, recipe]) =>
      momentEntry({ key, faction: "obsidian", name: humanize(key), recipe, ...OBSIDIAN_PLACE[key] }),
    ),
    ...Object.entries(RELIC_BOARD_FX).map(([key, recipe]) => {
      const relic = getRelicData(key);
      return momentEntry({
        key,
        kind: "relic",
        faction: "",
        name: relic?.name ?? key,
        text: relic?.text,
        recipe,
        scene: { destroyed: [planet] },
        planets: [planet],
        focus: [],
      });
    }),
  ];
}

/** Every animation, grouped by the page: signatures first, then the hero, then the rest. */
export const FX_CATALOG: FxEntry[] = [
  ...signatureEntries(),
  ...signatureBattleEntries(),
  ...heroEntries(),
  ...heroBattleEntries(),
  ...momentEntries(),
  ...WEAPONS.map((weapon): FxEntry => ({
    id: `volley:${weapon}`,
    kind: "volley",
    ...componentOf(`units:${weapon}`),
    recipe: { weapon, mark: weapon, ms: 3100 },
    tier: null,
    surface: "battle",
    scene: {},
    run: { heroId: weapon },
    focus: [],
  })),
];

export function fxEntry(id: string | null): FxEntry | undefined {
  return FX_CATALOG.find((entry) => entry.id === id);
}

/** The catalogue by faction (alphabetical), relics without a faction last. */
export function fxByFaction(): [string, FxEntry[]][] {
  const groups = new Map<string, FxEntry[]>();
  for (const entry of FX_CATALOG) {
    groups.set(entry.faction, [...(groups.get(entry.faction) ?? []), entry]);
  }
  return [...groups].sort(([a], [b]) => (a === "" ? 1 : b === "" ? -1 : a.localeCompare(b)));
}
