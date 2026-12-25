/**
 * Kluczowe momenty gry (RULES.md 64) — CZYSTE funkcje: wpis feedu Activity -> lista momentów
 * do animacji oraz zmiana fazy/rundy -> pasek przejścia. Rysowanie: `KeyMomentStage`
 * (momenty) i `PhaseSweep` (przejścia faz / „Your turn”).
 */
import type { ActivityEntry } from "@/api/useBoardEditor";
import type { EncoreMark } from "./heroBoardFx";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { getLeaderById } from "@/entities/lookup/leaders";
import { getTechData } from "@/entities/lookup/tech";
import { isCreussWormholeToken } from "@/entities/lookup/wormholeTokens";
import { PWS2_SUPERNOVA, signatureRecipe } from "./signatureFx";

/**
 * The units one signature note says were placed (RULES.md 64.5): base types with counts. `planet`
 * = the planet of that note, `null` for a note about the whole system (Star Forge, Orbital Drop).
 */
export type SignatureUnits = { position?: string; planet: string | null; units: Record<string, number> };

/** Al'raith Ix Ianovar, the Cabal breakthrough that opens The Fracture without a roll (T-0147). */
export const ALRAITH = "cabalbt";

/** Rin, the Master's Legacy: the hero whose moment counts the technologies it swapped. */
export const JOLNAR_HERO = "jolnarhero";

/**
 * Marker of the note that CONTINUES Ipswitch's hero scene: the ships Sleeper Cell hauls out of
 * the wrecks in a later entry (`_place_sleepers`, T-0172). Only this note opens a hero moment on
 * its own - any other hero's later note stays the ordinary feed line, never a purge replay.
 */
export const SLEEPER_TAKEN = "sleeper_taken";

export type KeyMoment =
  /** Bohater frakcji użyty (purge po rozpatrzeniu — R_leaders). */
  | {
      kind: "hero";
      seq: number;
      player: string;
      leaderId: string;
      replaced?: ReplacedTile[];
      /** Planety, do których bohater dołączył swoją kartę (Ul the Progenitor -> Elysium). */
      planets?: string[];
      /** How many units the hero really placed on each of those planets (Yin's infantry,
       *  Xxcha's PDS/mechs, RULES.md 64.4); absent = an old entry (the board count is used). */
      heroUnits?: Record<string, number>;
      /** The ships the hero really moved, base types with counts (L1Z1X's Helmsman, RULES.md
       *  64.4); absent = an old entry (the board's own ships in the system are drawn). */
      heroShips?: Record<string, number>;
      /** How many technologies the hero swapped (Rin's Genetic Memory: one `tech` fact of the
       *  hero's player per card swapped in, RULES.md 64.4); absent = none swapped. */
      heroTechs?: number;
      /** This moment CONTINUES the hero's scene instead of opening it: only the battle layer
       *  plays (Sleeper Cell's ships taken, T-0172). No portrait scene, no `diceGate`, no map
       *  fallback - the weld over the battle field is the whole moment. */
      battleOnly?: boolean;
      /** From the hero's own `ability_used` note in the entry (RULES.md 64.4): the player it took
       *  pieces from and the pieces it destroyed (Lyra Keen's Apollo, T-0162); absent = none. The
       *  same fields carry the ships Sleeper Cell took off the wrecks - that note has the
       *  `sleeper_taken` marker, so it is a hero moment even without the purge in its entry. */
      victim?: string | null;
      lost?: Record<string, number> | null;
      /** Gdzie zadziałał (fakty `area`): system, czyje zmiany, rodzaj zmiany. */
      areas?: HeroArea[];
    }
  /**
   * The Fracture weszła do gry (`player` = kto ją wprowadził). `via` = the component that brought it
   * in without a roll: Al'raith Ix Ianovar (`cabalbt`) has its own scene (T-0147).
   */
  | { kind: "fracture"; seq: number; player: string | null; via?: typeof ALRAITH }
  /** The faction's breakthrough was gained; `breakthroughId` = its card id from the fact (T-0105). */
  | { kind: "breakthrough"; seq: number; player: string; breakthroughId?: string | null }
  /** Żeton Custodians zdjęty z Mecatol Rex. */
  | { kind: "custodians"; seq: number; player: string | null }
  /**
   * Stellar Converter: the player's BOMBARDMENT ships fire at a planet in an adjacent system and
   * destroy it (fact `planet_destroyed` in the entry that purged the relic).
   */
  | { kind: "converter"; seq: number; player: string | null; planet: string; position: string }
  /**
   * A Creuss wormhole token opened in a system (Wormhole Generator, Creuss IFF, Icarus Drive —
   * RULES.md 62.19), or a unit's wormhole moved with it (Hil Colish's delta, `token` =
   * `whdelta`); `from` = the system it left when it was moved.
   */
  | {
      kind: "wormhole";
      seq: number;
      player: string | null;
      token: string;
      position: string;
      from: string | null;
    }
  /**
   * Empyrean Void Tether token placed / moved onto a border (RULES.md 62.20): `a`-`b` = the two
   * systems it separates; `from` = the border it left when moved.
   */
  | {
      kind: "tether";
      seq: number;
      player: string | null;
      a: string;
      b: string;
      from: [string, string] | null;
    }
  /** Deepwrought Oceanbound: coexistence begins in a system (`card` = ocean card gained). */
  | {
      kind: "tide";
      seq: number;
      player: string | null;
      position: string;
      planet: string;
      card: string | null;
    }
  /** Eanautic returns to its home system (RULES.md 62.26). */
  | { kind: "dive"; seq: number; player: string | null; from: string; to: string }
  /**
   * Crimson Rebellion (RULES.md 62.28): a breach placed / flipped / removed (`side` = the side it
   * shows now, or showed when it was removed), or the sever token.
   */
  | {
      kind: "crimson";
      seq: number;
      player: string | null;
      fx: CrimsonFx;
      position: string;
      side: "active" | "inactive" | null;
      count: number;
    }
  /**
   * Ral Nel Consortium (RULES.md 62.29): Survival Instinct ships flying in (`from` = the adjacent
   * system they left) and Last Dispatch.
   */
  | {
      kind: "ralnel";
      seq: number;
      player: string | null;
      fx: RalNelFx;
      position: string;
      from: string | null;
      count: number;
    }
  /**
   * The Obsidian (RULES.md 62.30): The Blade's Orchestra over the flipped home (`position`) with
   * marionette strings to the puppeted players' homes (`puppets`; `replaced` = the home tile
   * flipping 96a -> 96b).
   */
  | {
      kind: "obsidian";
      seq: number;
      player: string | null;
      fx: ObsidianFx;
      position: string;
      puppets: string[];
      replaced?: ReplacedTile[];
      /** Orchestra only: the faction that flipped (`faction_flipped` detail -> value). */
      from?: string;
      to?: string;
      /** Orchestra only: how many plot cards turned face up (`plot_revealed` facts); absent = none. */
      plots?: number;
    }
  /**
   * Faction signature (RULES.md 64.5): a public `ability_used` note whose component has a
   * recipe in `SIGNATURE_FX`; `positions` = the systems the note named (may be empty, then the
   * recipe's fallback target decides), `planets` = the planets inside them where the mark belongs
   * (a note names at most one; a system may gather several - Awaken), `units` = what each note
   * says was placed (a note without the field keeps the glyph's default specimen), `victim` =
   * the player the effect took a piece from (Indoctrination, Edict; absent = an old entry),
   * `lost` = the units it destroyed or captured (Exotrireme II, Devour; absent = an old entry
   * whose glyph keeps its silhouette).
   */
  | {
      kind: "signature";
      /** A specific public outcome, not the generic note for using the component. */
      boardMark?: EncoreMark;
      /** Visionaria's payment and optional research are two commits of one event. */
      paymentSeq?: number;
      hitShip?: string;
      detail?: string;
      sourcePosition?: string;
      seq: number;
      player: string;
      ability: string;
      positions: string[];
      planets: string[];
      units: SignatureUnits[];
      victim: string | null;
      lost: Record<string, number> | null;
    };

/** Board effects of the Obsidian (`OBSIDIAN_BOARD_FX`). */
export type ObsidianFx = "orchestra";

/** Board effects of the Ral Nel Consortium (`RALNEL_BOARD_FX`). */
export type RalNelFx = "survival" | "dispatch";

/** Board effects of the Crimson Rebellion (`CRIMSON_BOARD_FX`). */
export type CrimsonFx =
  | "breachopen"
  | "breachignite"
  | "breachquiet"
  | "breachseal"
  | "sever";

/** Sever token id (`assets/data/tokens`, backend `faction_tokens.SEVER`). */
export const SEVER_TOKEN = "severed";

/** Relic whose purge + `planet_destroyed` fact is the Stellar Converter moment. */
export const STELLAR_CONVERTER = "stellarconverter";

/** Kafel wymieniony w tym samym wpisie (Nova Seed): mapa pokazuje stary do chwili wybuchu. */
export type ReplacedTile = { position: string; from: string };

/** Miejsce działania bohatera: `self` = jednostki/żetony samego bohatera, inaczej rywala. */
export type HeroArea = {
  position: string;
  self: boolean;
  /** `frontier` / `explore`: frontier token placed / explored (Multiverse Shift, RULES.md 62.20).
   * `time_warp` / `time_warp_token`: the Nomad flagship's system / a system with a Nomad command
   * token under Time Warp (RULES.md 62.21). `kyver`: a rival's home system under Kyver's Guild of
   * Spies (RULES.md 62.22). `benediction_origin` / `benediction`: the system whose space area
   * Benediction moves / the system where its space combat is fought (RULES.md 62.23).
   * `nekro_devour`: the system of the planet Devour World consumes (RULES.md 62.24).
   * `keleres_overwing` / `keleres_covenant` / `keleres_archon`: the space combat Overwing Zeta
   * joins / the Keleres home of Erwan's Covenant / Mecatol Rex of Operation Archon (62.25).
   * `bastion_apollo`: the system where Entity 4X41A "Apollo" rolls against rival units (62.27).
   * `crimson_fragment`: the space combat Fragment Reality brings its ships to (62.28).
   * `ralnel_signal`: the Ral Nel home and every system with their units under Signal Intrusion
   * (62.29). `firmament_coil`: the homes of the players whose control tokens Sharsiss placed;
   * `obsidian_eternity`: every system with a planet Sharsiss Hollow readied (62.30). */
  kind:
    | "gain"
    | "loss"
    | "token_removed"
    | "frontier"
    | "explore"
    | "time_warp"
    | "time_warp_token"
    | "kyver"
    | "benediction_origin"
    | "benediction"
    | "nekro_devour"
    | "keleres_overwing"
    | "keleres_covenant"
    | "keleres_archon"
    | "deepwroughtwave"
    | "bastion_apollo"
    | "crimson_fragment"
    | "ralnel_signal"
    | "firmament_coil"
    | "obsidian_eternity";
};

/** Rozpoznanie typu lidera (wstrzykiwane — w aplikacji `getLeaderById`). */
export type IsHero = (leaderId: string) => boolean;

/** Kontekst wpisu dla tabeli handlerów. */
type MomentContext = { isHero: IsHero; history: readonly ActivityEntry[]; archive?: string };

type MomentHandler = (entry: ActivityEntry, ctx: MomentContext) => KeyMoment[];

/**
 * Tabela momentów: każdy handler czyta JEDEN rodzaj faktów i zwraca `[]`, gdy go nie ma.
 * Nowy moment = nowy handler w tabeli; animacja komponentu frakcji = jeden wpis w `SIGNATURE_FX`
 * (RULES.md 64.5). Bez rozrastania łańcucha `if`/`else`.
 */
const MOMENT_HANDLERS: MomentHandler[] = [
  fractureMoments,
  playerMoments,
  converterMoments,
  wormholeMoments,
  tetherMoments,
  deepwroughtMoments,
  crimsonMoments,
  ralnelMoments,
  obsidianMoments,
  resolvedBoardMoments,
  signatureMoments,
  supernovaMoments,
];

/** God-Mode: tylko wejście Fracture jest pokazywane (reszta to edycja stanu, RULES.md 64.2). */
const GOD_MODE_HANDLERS: MomentHandler[] = [fractureMoments];

/** Momenty jednego NOWEGO wpisu feedu (kolejność = kolejność animacji). */
export function momentsForEntry(
  entry: ActivityEntry, isHero: IsHero, history: readonly ActivityEntry[] = [], archive?: string,
): KeyMoment[] {
  const ctx: MomentContext = { isHero, history, archive };
  const handlers =
    entry.activity.kind === "godmode" ? GOD_MODE_HANDLERS : MOMENT_HANDLERS;
  const out = handlers.flatMap((handler) => handler(entry, ctx));
  // Fracture otwiera scenę: jeśli w jednym wpisie jest kilka momentów (przełom -> rzut 1/10),
  // najpierw przełom, potem Fracture.
  return out.sort((x, y) => order(x) - order(y));
}

/** The Fracture weszła do gry (`player` = kto ją wprowadził). */
function fractureMoments({ seq, activity: a }: ActivityEntry): KeyMoment[] {
  // Al'raith Ix Ianovar puts The Fracture into play in the same step that unlocks it, without the
  // roll (`src/core/expeditions.py` gain_breakthrough): both facts share one entry.
  const alraith = a.facts.some((f) => f.type === "breakthrough_unlocked" && f.value === ALRAITH);
  return a.facts
    .filter((f) => f.type === "fracture_entered")
    .map((f) => ({
      kind: "fracture",
      seq,
      player: f.player_id ?? a.actor_id,
      ...(alraith ? { via: ALRAITH } : {}),
    }));
}

/**
 * bohater / przełom / Custodians — w kolejności faktów, bo jeden wpis może zawierać kilka.
 * Bohater: purge po użyciu (R_leaders) albo efekt trwający `leaders:<bohater>` (np. Letnev
 * „place this card near the game board”) — jeden moment na bohatera we wpisie.
 */
function playerMoments(entry: ActivityEntry, { isHero }: MomentContext): KeyMoment[] {
  const a = entry.activity;
  const seq = entry.seq;
  const out: KeyMoment[] = [];

  for (const f of a.facts) {
    // Bohater: purge po użyciu (R_leaders) albo efekt trwający `leaders:<bohater>` (np. Letnev
    // „place this card near the game board”) — jeden moment na bohatera we wpisie. A hero's note
    // in a LATER entry opens its scene only when the note asks for it (Sleeper Cell's taken
    // ships, T-0172): seven other heroes write plain hero notes in later entries and must not
    // replay their purge scene. Still one moment per hero per entry.
    const heroId =
      f.type === "leader" && f.detail === "purged"
        ? f.value
        : f.type === "effect" && f.value?.startsWith("leaders:")
          ? f.value.slice("leaders:".length)
          : f.type === "ability_used" &&
              f.marker === SLEEPER_TAKEN &&
              f.value?.startsWith("leaders:")
            ? f.value.slice("leaders:".length)
            : null;
    // A marked note continues the scene that already played: the weld is the whole moment.
    const battleOnly = f.type === "ability_used" && f.marker === SLEEPER_TAKEN;
    if (heroId && f.player_id && isHero(heroId)) {
      if (!out.some((m) => m.kind === "hero" && m.leaderId === heroId)) {
        out.push({
          kind: "hero",
          seq,
          player: f.player_id,
          leaderId: heroId,
          ...(battleOnly ? { battleOnly: true } : {}),
        });
      }
    } else if (f.type === "attached" && f.value && isHero(f.value) && a.actor_id) {
      // Bohater dołączony do planety zamiast purge (Geoform: karta zostaje przy Elysium).
      const planets = f.detail ? [f.detail] : [];
      const known = out.find((m) => m.kind === "hero" && m.leaderId === f.value);
      if (known?.kind === "hero") known.planets = [...(known.planets ?? []), ...planets];
      else out.push({ kind: "hero", seq, player: f.player_id ?? a.actor_id, leaderId: f.value, planets });
    } else if (f.type === "breakthrough_unlocked" && f.player_id) {
      out.push({ kind: "breakthrough", seq, player: f.player_id, breakthroughId: f.value ?? null });
    } else if (f.type === "custodians_removed") {
      // Kto zdjął: gracz, który w tym samym wpisie zyskał punkt (żeton daje 1 VP), inaczej sprawca.
      const scorer = a.facts.find((x) => x.type === "vp" && (x.delta ?? 0) > 0)?.player_id;
      out.push({ kind: "custodians", seq, player: scorer ?? a.actor_id });
    }
  }
  // Wymiana kafla (fakt `tile_replaced`, detail "<stary>><nowy>") należy do bohatera z wpisu.
  const replaced = a.facts
    .filter((f) => f.type === "tile_replaced" && f.value && f.detail?.includes(">"))
    .map((f) => ({ position: f.value ?? "", from: (f.detail ?? "").split(">")[0] }));
  const hero = out.find((m) => m.kind === "hero");
  if (hero?.kind === "hero" && replaced.length > 0) hero.replaced = replaced;
  // Miejsca działania bohatera (fakty `area` — tylko we wpisie z użyciem bohatera).
  const areas = a.facts
    .filter((f) => f.type === "area" && f.value && AREA_KINDS.has(f.detail ?? ""))
    .map((f) => ({
      position: f.value ?? "",
      self: f.player_id === (hero?.kind === "hero" ? hero.player : null),
      kind: f.detail as HeroArea["kind"],
    }));
  if (hero?.kind === "hero" && areas.length > 0) hero.areas = areas;
  // The hero owns both named areas, not necessarily the fleet. Only the player
  // losing units at the origin was moved (activity._hero_area_facts).
  if (hero?.kind === "hero" && hero.leaderId === "mahacthero") {
    const origin = areas.find((area) => area.kind === "benediction_origin");
    const moved = origin && a.facts.find((f) =>
      f.type === "area" && f.detail === "loss" && f.value === origin.position);
    if (moved?.player_id) hero.victim = moved.player_id;
  }
  // The exact planet a hero acted on (fact `hero_planet` - Devour World, RULES.md 62.24). A hero
  // that places ground forces names each planet again WITH a count (Yin, RULES.md 64.4): the
  // planet list is de-duplicated and the counts let the mark draw the pieces that really landed.
  const heroPlanets: string[] = [];
  const heroUnits: Record<string, number> = {};
  for (const f of a.facts) {
    if (f.type !== "hero_planet" || !f.value) continue;
    if (!heroPlanets.includes(f.value)) heroPlanets.push(f.value);
    if (f.delta !== null && f.delta !== undefined) heroUnits[f.value] = f.delta;
  }
  if (hero?.kind === "hero" && heroPlanets.length > 0) {
    hero.planets = [...(hero.planets ?? []), ...heroPlanets];
  }
  if (hero?.kind === "hero" && Object.keys(heroUnits).length > 0) hero.heroUnits = heroUnits;
  // The ships a hero really moved (fact `hero_ship` - L1Z1X's Helmsman, RULES.md 64.4), base
  // types with counts: the mark draws those sprites, not the ones already standing in the system.
  const heroShips: Record<string, number> = {};
  for (const f of a.facts) {
    if (f.type !== "hero_ship" || !f.value) continue;
    heroShips[f.value] = (heroShips[f.value] ?? 0) + (f.delta ?? 0);
  }
  if (hero?.kind === "hero" && Object.keys(heroShips).length > 0) hero.heroShips = heroShips;
  // The technologies a hero swapped in (Rin: each swap returns one card and gains another, so
  // the entry has one `tech` fact of the hero's player per swap - `src/core/activity.py`).
  if (hero?.kind === "hero" && hero.leaderId === JOLNAR_HERO) {
    const swapped = a.facts.filter((f) => f.type === "tech" && f.player_id === hero.player).length;
    if (swapped > 0) hero.heroTechs = swapped;
  }
  // The hero's own note (`ability_used` = `leaders:<hero>`): whose pieces it took and which ones
  // it destroyed (Apollo's `lost`, T-0064) - the battle and map glyphs draw those pieces (T-0162).
  if (hero?.kind === "hero") {
    for (const f of a.facts) {
      if (f.type !== "ability_used" || f.value !== `leaders:${hero.leaderId}`) continue;
      if (f.victim) hero.victim = f.victim;
      if (f.lost) {
        const lost = hero.lost ?? (hero.lost = {});
        for (const [baseType, count] of Object.entries(f.lost)) lost[baseType] = (lost[baseType] ?? 0) + count;
      }
    }
  }
  return out;
}

/**
 * Stellar Converter (RULES.md 64.4a): zniszczona planeta we wpisie, w którym relikt zszedł
 * z gry (The Silver Flame też niszczy planety — dom gracza — ale to nie ten moment).
 */
function converterMoments({ seq, activity: a }: ActivityEntry): KeyMoment[] {
  const out: KeyMoment[] = [];
  const converterUsed = a.facts.some(
    (f) => f.type === "relic" && f.value === STELLAR_CONVERTER && f.detail === "lost",
  );
  if (!converterUsed) return out;
  for (const f of a.facts) {
    if (f.type === "planet_destroyed" && f.value) {
      out.push({ kind: "converter", seq, player: a.actor_id, planet: f.value, position: f.detail ?? "" });
    }
  }
  return out;
}

/**
 * Creuss wormhole token placed / moved (Wormhole Generator, Creuss IFF, Icarus Drive) or the
 * Hil Colish carrying its delta wormhole — but not when a hero swap carried the token with its
 * tile (the tokens "move" there only because the systems traded places).
 */
function wormholeMoments({ seq, activity: a }: ActivityEntry): KeyMoment[] {
  const out: KeyMoment[] = [];
  const swapped = a.facts.some((f) => f.type === "tile_replaced");
  if (!swapped) {
    for (const f of a.facts) {
      if (f.type !== "faction_token" || !isCreussWormholeToken(f.value) || !f.position) continue;
      const left = a.facts.find(
        (x) => x.type === "faction_token_removed" && x.value === f.value && x.position,
      );
      out.push({
        kind: "wormhole",
        seq,
        player: a.actor_id,
        token: f.value ?? "",
        position: f.position,
        from: left?.position ?? null,
      });
    }
  }
  // A wormhole carried by a unit moved with it (Hil Colish's delta, RULES.md 62.19): the same
  // portal - a vortex opens where it arrived and collapses where it left. Token id of that
  // wormhole type in the token data (`wh<type>`) = its image and its recipe.
  if (!swapped) {
    for (const f of a.facts) {
      if (f.type !== "unit_wormhole" || !f.value || !f.position) continue;
      const left = a.facts.find(
        (x) => x.type === "unit_wormhole_removed" && x.value === f.value && x.player_id === f.player_id,
      );
      out.push({
        kind: "wormhole",
        seq,
        player: f.player_id ?? a.actor_id,
        token: unitWormholeToken(f.value),
        position: f.position,
        from: left?.position ?? null,
      });
    }
  }
  return out;
}

/**
 * Empyrean Void Tether (RULES.md 62.20): a faction token kept in a BORDER zone
 * (`border:<other system>` of the lower position) - a border effect, not a system one.
 */
function tetherMoments({ seq, activity: a }: ActivityEntry): KeyMoment[] {
  const out: KeyMoment[] = [];
  for (const f of a.facts) {
    const pair = tetherBorder(f);
    if (f.type !== "faction_token" || !pair) continue;
    const left = a.facts.find((x) => x.type === "faction_token_removed" && tetherBorder(x));
    out.push({
      kind: "tether",
      seq,
      player: f.player_id ?? a.actor_id,
      a: pair[0],
      b: pair[1],
      from: left ? tetherBorder(left) : null,
    });
  }
  return out;
}

/**
 * Deepwrought (RULES.md 62.26): the water rises where coexistence begins; the mech dives home.
 */
function deepwroughtMoments({ seq, activity: a }: ActivityEntry): KeyMoment[] {
  const out: KeyMoment[] = [];
  const cards = a.facts.filter((f) => f.type === "ocean_card" && f.detail === "gained");
  let next = 0;
  for (const f of a.facts) {
    if (f.type === "coexisting" && f.value && f.position) {
      const card = cards[next++]?.value ?? null;
      out.push({ kind: "tide", seq, player: f.player_id, position: f.position, planet: f.value, card });
    } else if (f.type === "eanautic_dive" && f.value && f.detail) {
      out.push({ kind: "dive", seq, player: f.player_id, from: f.value, to: f.detail });
    }
  }
  return out;
}

type BoardMoment = Extract<KeyMoment, { kind: "signature" }>;

// Skip-grant is silent. A normal production step can never prove a rebuild.
// Only consume the uninterrupted run of grants and orders inside this space combat.
function splicerOrders(a: ActivityEntry["activity"], history: readonly ActivityEntry[]) {
  if (a.action !== "tactical.produce" || a.step !== "SPACE_COMBAT") return [];
  const grants: { player: string; dock: string; ship: string }[] = [];
  const orders = [a];
  for (let i = history.length - 1; i >= 0; i--) {
    const prev = history[i].activity;
    if (prev.kind === "godmode" || prev.round !== a.round || prev.phase !== a.phase ||
        prev.turn_player !== a.turn_player || prev.step !== a.step) break;
    if (prev.action === "tactical.produce") {
      if (grants.length) break;
      orders.unshift(prev);
      continue;
    }
    const offers = prev.facts.flatMap(f => {
      if (f.type !== "ability_used" || f.value !== "technologies:subatomic" || !f.position || !f.player_id) return [];
      const ship = /^produces a (\w+) at the home dock$/.exec(f.detail ?? "")?.[1];
      return ship ? [{ player: f.player_id, dock: f.position, ship }] : [];
    });
    if (!offers.length) break;
    grants.unshift(...offers);
  }
  const rebuilt = [];
  for (const order of orders) {
    for (const f of order.facts) {
      if (f.type !== "units" || !f.delta || f.delta < 0) continue;
      // One grant note can cover a whole stack of identical losses.
      const i = grants.findIndex(g => g.player === f.player_id && g.ship === f.value);
      if (i < 0) continue;
      const [grant] = grants.splice(i, 1);
      if (order === a) rebuilt.push({ ...grant, count: f.delta });
    }
  }
  return rebuilt;
}

/** Match outcomes, not announcements. In particular a generic note on accepting an
 * offer, a plot reveal and the agent's accompanying use note are not extra runs. */
function resolvedBoardMoments({ seq, activity: a }: ActivityEntry, { history, archive }: MomentContext): BoardMoment[] {
  const out: BoardMoment[] = [];
  function add(boardMark: EncoreMark, player: string, positions: string[], data: Partial<BoardMoment>) {
    out.push({
      kind: "signature", ability: `moment:${boardMark}`, boardMark, player, positions, seq,
      planets: [], units: [], victim: null, lost: null, ...data,
    });
  }
  const previous = history.at(-1);
  const prior = previous?.activity;
  const before = prior && prior.kind !== "godmode" && prior.round === a.round &&
    prior.phase === a.phase && prior.turn_player === a.turn_player ? prior.facts : [];
  for (const f of a.facts) {
    const player = f.player_id;
    if (!player) continue;
    const planet = f.planet ?? null;
    const units = f.units ? [{ planet, units: f.units }] : [];
    if (f.type === "sundered" && f.position) {
      const fleet = out.find(m => m.boardMark === "sundered" && m.victim === player && m.positions[0] === f.position);
      const lost = fleet?.lost ?? {};
      for (const [unit, count] of Object.entries(f.units ?? {})) lost[unit] = (lost[unit] ?? 0) + count;
      if (!fleet) add("sundered", player, [f.position], { victim: player, lost });
    } else if ((f.type === "icon_rally" || f.type === "crimson_swap") && f.value && f.detail) {
      add(f.type === "icon_rally" ? "icon" : "mirrorswap", player, [f.value, f.detail], { units });
    } else if (f.type === "obsidian_fx" && f.detail === "obsidian_seethe" && f.value) {
      add("seethe", player, [f.value], { units, planets: planet ? [planet] : [] });
    } else if (f.type === "ability_used" && f.value === "technologies:parasite-obs" && f.position && f.lost) {
      // An explicit {} is a survivor (X-89), not an invitation to show a kill.
      add("parasite", player, [f.position], {
        ability: f.value, planets: planet ? [planet] : [], victim: f.victim ?? null, lost: f.lost,
      });
    } else if (f.type === "ability_used" && f.value === "technologies:nanomachines" && f.detail) {
      if (f.detail.startsWith("places 1 PDS on ") && f.position) {
        add("nanomachines", player, [f.position], {
          ability: f.value, detail: f.detail, planets: planet ? [planet] : [], units: [{ planet, units: { pds: 1 } }],
        });
      } else if (/^repairs [1-9]/.test(f.detail)) {
        const repairs = a.facts.flatMap(r =>
          r.type === "repaired" && r.player_id === player && r.position && r.value && r.delta && r.delta > 0
            ? [{ position: r.position, planet: r.detail === "space" ? null : r.detail, units: { [r.value]: r.delta } }]
            : []);
        if (repairs.length) add("nanomachines", player, [...new Set(repairs.map(r => r.position))], {
          ability: f.value, detail: "repair", units: repairs,
        });
      } else if (f.detail === "discards 1 action card and draws 1") {
        add("nanomachines", player, [], { ability: f.value, detail: "cards" });
      }
    }
  }
  for (const { player, dock, ship, count } of splicerOrders(a, history)) {
    add("subatomic", player, [dock], {
      ability: "technologies:subatomic", units: [{ planet: null, units: { [ship]: count } }],
    });
  }
  // A participant can pay without gaining a technology; the archive can already
  // have it. Only an explicit "also gains" note gives the archive its own plate.
  const select = "breakthroughs:deepwroughtbt";
  const copy = a.facts.find(f => f.type === "ability_used" && f.value === select && f.detail?.startsWith("also gains "));
  for (const payment of [...before, ...a.facts]) {
    if (payment.type !== "ability_used" || payment.value !== select || !payment.detail?.startsWith("spends ") ||
        !payment.position || !payment.player_id) continue;
    const here = a.facts.includes(payment);
    const research = a.facts.some(f => f.type === "tech" && f.player_id === payment.player_id && f.value);
    if (!here && !research && !copy) continue;
    const owner = copy?.player_id ?? archive ?? a.turn_player;
    if (!owner) continue;
    add("visionaria", owner, [payment.position], {
      ability: select, victim: payment.player_id, detail: copy ? "both" : research ? "research" : "payment",
      paymentSeq: here ? seq : previous?.seq,
    });
  }
  return out;
}

/**
 * Faction signature moments (RULES.md 64.5): a PUBLIC `ability_used` note whose component has a
 * recipe in `SIGNATURE_FX`. Hero notes are skipped (the hero scene owns them), and several notes
 * of one component in a single entry collapse into one moment with all their systems - one
 * animation, not five.
 */
function signatureMoments(
  { seq, activity: a }: ActivityEntry,
  { isHero }: MomentContext,
): KeyMoment[] {
  const byComponent = new Map<
    string,
    {
      player: string;
      hitShip?: string;
      detail?: string;
      ability: string;
      sourcePosition?: string;
      positions: string[];
      planets: string[];
      units: SignatureUnits[];
      victim: string | null;
      lost: Record<string, number> | null;
    }
  >();
  for (const f of a.facts) {
    if (f.type !== "ability_used" || !f.value || !f.player_id) continue;
    if (f.value.startsWith("leaders:") && isHero(f.value.slice("leaders:".length))) continue;
    if (!signatureRecipe(f.value, f.detail)) continue;
    // Putting a pact into play is not its bonus. The PAX Gate action does
    // not place infantry, and a Silver Flame purge is not another roll.
    if (f.value === "promissory_notes:dark_pact" && f.detail !== "you each gain 1 TG") continue;
    if (f.value === "promissory_notes:blood_pact" && f.detail !== "+4 votes") continue;
    if (f.value === "technologies:lgf" && f.units?.infantry !== 1) continue;
    if (f.value === "relics:thesilverflame" && !/^rolled (10|[1-9])$/.test(f.detail ?? "")) continue;
    if (f.value === "breakthroughs:yinbt" && !f.detail?.startsWith("alliance: ")) continue;
    // Both Shard triggers can speak on transfer. Only the recipient gained a point.
    const shard = f.value === "relics:shard";
    if (shard && !a.facts.some((r) => r.type === "relic" && r.value === "shard" &&
      r.detail === "gained" && r.player_id === f.player_id)) continue;
    const jump = f.value === "units:nomad_flagship" || f.value === "units:nomad_flagship2";
    if (jump && (!f.source_position || !f.position || f.source_position === f.position)) continue;
    if (f.value === "breakthroughs:naazbt" && !f.detail?.startsWith("Eidolon Maximum in system ") &&
      !f.detail?.startsWith("Eidolon Maximum gone") && f.detail !== "Eidolon Maximum repaired") continue;
    const key = f.value === "breakthroughs:naazbt" ? `${f.value}|${f.detail}`
      : jump ? `${f.value}|${f.source_position}|${f.position}` : `${f.value}|${f.player_id}`;
    const slot = byComponent.get(key) ?? {
      ability: f.value,
      player: f.player_id,
      positions: [],
      planets: [],
      units: [],
      victim: null,
      lost: null,
    };
    if (f.position && !slot.positions.includes(f.position)) slot.positions.push(f.position);
    if (f.planet && !slot.planets.includes(f.planet)) slot.planets.push(f.planet);
    // `{}` is a fact too (nothing placed): only a missing field keeps the glyph's default.
    if (f.units) slot.units.push({ planet: f.planet ?? null, units: f.units });
    if (f.victim) slot.victim = f.victim;
    if (jump && f.source_position) slot.sourcePosition = f.source_position;
    if (shard) slot.victim = a.facts.find((r) => r.type === "relic" && r.value === "shard" && r.detail === "lost")?.player_id ?? null;
    if (f.detail && ["breakthroughs:yinbt", "breakthroughs:naazbt", "relics:obsidian", "relics:thesilverflame"].includes(f.value)) {
      slot.detail = f.detail;
    }
    if (f.value === "units:naaz_mech_space" && !f.position) {
      const position = /^Eidolon again in system (\S+)$/.exec(f.detail ?? "")?.[1];
      if (position) slot.positions.push(position);
    }
    if (f.value === "abilities:devotion") {
      slot.hitShip = /^1 hit on ([a-z0-9_]+)$/.exec(f.detail ?? "")?.[1];
    }
    // The units the effect destroyed or captured (Exotrireme II, Devour): one glyph, so the
    // counts of every note of this component in the entry are summed.
    if (f.lost) {
      const lost = slot.lost ?? (slot.lost = {});
      for (const [baseType, count] of Object.entries(f.lost)) {
        lost[baseType] = (lost[baseType] ?? 0) + count;
      }
    }
    byComponent.set(key, slot);
  }
  return [...byComponent.values()].map((slot) => ({
    kind: "signature" as const,
    seq,
    player: slot.player,
    ability: slot.ability,
    ...(slot.sourcePosition && { sourcePosition: slot.sourcePosition }),
    ...(slot.detail && { detail: slot.detail }),
    ...(slot.hitShip && { hitShip: slot.hitShip }),
    positions: slot.positions,
    planets: slot.planets,
    units: slot.units,
    victim: slot.victim,
    lost: slot.lost,
  }));
}

/**
 * Prototype War Sun II (PAX) made a flagship system a supernova for this action: the public fact
 * `supernova` (`src/core/activity.py` _supernova_facts: owner + system) starts its signature on
 * that system. One moment per entry, with every system the entry names.
 */
function supernovaMoments({ seq, activity: a }: ActivityEntry): KeyMoment[] {
  const facts = a.facts.filter((f) => f.type === "supernova" && f.position);
  const player = facts[0]?.player_id ?? a.actor_id;
  if (facts.length === 0 || !player) return [];
  const positions = [...new Set(facts.map((f) => f.position as string))];
  return [
    {
      kind: "signature",
      seq,
      player,
      ability: PWS2_SUPERNOVA,
      positions,
      planets: [],
      units: [],
      victim: null,
      lost: null,
    },
  ];
}

/**
 * The units a MAP signature draws: what its notes say was placed, else what they say was taken
 * (`lost` - the unit type Vortex captured, T-0147). The map mark has no field of its own for taken
 * units, so they travel as `units` and the glyph decides whose colour they wear.
 */
export function signatureMapUnits(m: Extract<KeyMoment, { kind: "signature" }>): SignatureUnits[] {
  if (m.units.length > 0 || !m.lost) return m.units;
  return [{ planet: m.planets[0] ?? null, units: m.lost }];
}

/** Board moments of the Crimson Rebellion (RULES.md 62.28), one per fact. */
function crimsonMoments({ seq, activity: a }: ActivityEntry): KeyMoment[] {
  // A hero swap carries breaches and tokens along with their tile: nothing opened or closed.
  const swapped = a.facts.some((f) => f.type === "tile_replaced");
  const out: KeyMoment[] = [];
  for (const f of a.facts) {
    const base = { kind: "crimson" as const, seq, player: f.player_id ?? a.actor_id, side: null };
    const count = f.delta ?? 1;
    const position = f.position;
    if (!position) continue;
    if (swapped) {
      continue;
    } else if (f.type === "breach_placed" || f.type === "breach_removed" || f.type === "breach_flipped") {
      const side = f.value === "active" ? "active" : "inactive";
      const fx: CrimsonFx =
        f.type === "breach_placed"
          ? "breachopen"
          : f.type === "breach_removed"
            ? "breachseal"
            : side === "active"
              ? "breachignite"
              : "breachquiet";
      out.push({ ...base, fx, position, side, count });
    } else if (f.type === "faction_token" && f.value === SEVER_TOKEN) {
      out.push({ ...base, player: a.actor_id, fx: "sever", position, count: 1 });
    }
  }
  return out;
}

/** Board moments of the Ral Nel Consortium (RULES.md 62.29), one per fact. */
function ralnelMoments({ seq, activity: a }: ActivityEntry): KeyMoment[] {
  const out: KeyMoment[] = [];
  for (const f of a.facts) {
    const base = { kind: "ralnel" as const, seq, player: f.player_id ?? a.actor_id };
    if (f.type === "survival_instinct" && f.value) {
      out.push({ ...base, fx: "survival", position: f.value, from: f.detail ?? null, count: f.delta ?? 1 });
    } else if (f.type === "last_dispatch" && f.position) {
      out.push({ ...base, fx: "dispatch", position: f.position, from: null, count: 1 });
    }
  }
  return out;
}

/**
 * Board moments of the Obsidian (RULES.md 62.30): one Blade's Orchestra per entry (the flipped home
 * + the puppeted homes, the home tile flip as `replaced`). Seethe is a resolved board event.
 */
function obsidianMoments({ seq, activity: a }: ActivityEntry): KeyMoment[] {
  const fx = a.facts.filter((f) => f.type === "obsidian_fx" && f.value);
  const out: KeyMoment[] = [];
  const home = fx.find((f) => f.detail === "obsidian_orchestra");
  if (home?.value) {
    const flip = a.facts.find((f) => f.type === "faction_flipped" && f.value);
    const replaced = a.facts
      .filter((f) => f.type === "tile_replaced" && f.value === home.value && f.detail?.includes(">"))
      .map((f) => ({ position: f.value ?? "", from: (f.detail ?? "").split(">")[0] }));
    const player = home.player_id ?? a.actor_id;
    // The plot cards the flip turned face up (public once revealed, RULES.md 62.30).
    const plots = a.facts.filter(
      (f) => f.type === "plot_revealed" && (f.player_id ?? a.actor_id) === player,
    ).length;
    out.push({
      kind: "obsidian",
      seq,
      player,
      fx: "orchestra",
      position: home.value,
      puppets: fx.filter((f) => f.detail === "obsidian_marionette").map((f) => f.value ?? ""),
      ...(replaced.length > 0 ? { replaced } : {}),
      ...(plots > 0 ? { plots } : {}),
      // The portrait scene shows the old faction turning into the new one.
      from: flip?.detail ?? "firmament",
      to: flip?.value ?? "obsidian",
    });
  }
  return out;
}

const AREA_KINDS = new Set([
  "gain",
  "loss",
  "token_removed",
  "frontier",
  "explore",
  "time_warp",
  "time_warp_token",
  "kyver",
  "benediction_origin",
  "benediction",
  "nekro_devour",
  "keleres_overwing",
  "keleres_covenant",
  "keleres_archon",
  "deepwroughtwave",
  "bastion_apollo",
  "crimson_fragment",
  "ralnel_signal",
  "firmament_coil",
  "obsidian_eternity",
]);

/** Void Tether token id (`assets/data/tokens`, backend `faction_tokens.VOID_TETHER`). */
export const VOID_TETHER = "voidtether";
const BORDER_PREFIX = "border:";

/** The two systems of a Void Tether fact (`position` + `detail` "border:<other>"), else null. */
export function tetherBorder(f: {
  value?: string | null;
  detail?: string | null;
  position?: string | null;
}): [string, string] | null {
  if (f.value !== VOID_TETHER || !f.position || !f.detail?.startsWith(BORDER_PREFIX)) return null;
  return [f.position, f.detail.slice(BORDER_PREFIX.length)];
}

/** Token id of a unit-carried wormhole type (`delta` -> `whdelta`, `assets/data/tokens`). */
export function unitWormholeToken(type: string): string {
  return `wh${type.toLowerCase()}`;
}

function order(m: KeyMoment): number {
  return m.kind === "fracture" ? 1 : 0;
}

/** Główne fazy z paskiem przejścia (podfazy `status.*` liczą się jako swoja faza). */
export const PHASE_LABEL: Record<string, string> = {
  strategy: "Strategy Phase",
  action: "Action Phase",
  status: "Status Phase",
  agenda: "Agenda Phase",
};

export type SweepVariant = "round" | "strategy" | "action" | "status" | "agenda" | "turn";

export type Sweep = {
  /** Unikalny klucz (restart animacji). */
  id: string;
  variant: SweepVariant;
  title: string;
  subtitle: string | null;
};

/** Normalizacja fazy do głównej: `"status.scoring"` -> `"status"`. */
export function mainPhaseOf(phase: string | null | undefined): string {
  return (phase ?? "").split(".")[0];
}

/**
 * Pasek przejścia przy zmianie głównej fazy (`null` = brak przejścia / faza bez paska).
 * Wejście w fazę strategii albo wzrost numeru rundy = NOWA RUNDA (mocniejszy akcent).
 */
export function phaseSweep(
  prev: { phase: string; round: number | undefined },
  next: { phase: string; round: number | undefined },
): Sweep | null {
  if (prev.phase === next.phase) return null;
  const label = PHASE_LABEL[next.phase];
  if (!label) return null;
  const round = next.round;
  const newRound =
    next.phase === "strategy" ||
    (round !== undefined && prev.round !== undefined && round > prev.round);
  if (newRound && round !== undefined) {
    return { id: `round-${round}-${next.phase}`, variant: "round", title: `Round ${round}`, subtitle: label };
  }
  return {
    id: `${next.phase}-${round ?? "?"}`,
    variant: next.phase as SweepVariant,
    title: label,
    subtitle: round !== undefined ? `Round ${round}` : null,
  };
}

/**
 * The info notice for a phase change (T-0276): "Action phase begins" / "Round N begins".
 * `null` = no main-phase change. Same detection as the sweep band, so the notice and the
 * animation never disagree.
 */
export function phaseNotice(
  prev: { phase: string; round: number | undefined },
  next: { phase: string; round: number | undefined },
): string | null {
  const sweep = phaseSweep(prev, next);
  if (!sweep) return null;
  if (sweep.variant === "round" && next.round !== undefined) {
    return `Round ${next.round} begins`;
  }
  const label = PHASE_LABEL[next.phase];
  return label ? `${label} begins` : null;
}

/** For these marks `player` identifies the affected fleet, not the Crimson actor. */
export function isCrimsonTargetMoment(moment: KeyMoment): boolean {
  return moment.kind === "signature" && (moment.boardMark === "sundered" || moment.boardMark === "mirrorswap");
}

/** Shared by the saga cover and captioned stage scenes. Wordless board marks use it only in the saga. */
export type KeyMomentCaption = { eyebrow: string; title: string; detail: string };

/** Display-name resolvers for {@link keyMomentCaption}; every field is optional. */
export type KeyMomentCaptionNames = {
  planetName?: (id: string) => string;
  leaderName?: (id: string) => string;
  breakthroughName?: (id: string | null | undefined) => string | null;
  /** The Stellar Converter relic's display name; defaults to "Stellar Converter". */
  relicName?: string;
  wormholeName?: (token: string) => string;
  /** The moment owner's display name, used where the stage shows no other detail. */
  ownerName?: string | null;
};

const CRIMSON_CAPTIONS: Record<CrimsonFx, { eyebrow: string; title: string; text: string }> = {
  breachopen: { eyebrow: "Breach", title: "A breach opens", text: "" },
  breachignite: {
    eyebrow: "Incursion",
    title: "The breach is active",
    text: "All systems that contain active breaches are adjacent",
  },
  breachquiet: { eyebrow: "Incursion", title: "The breach falls silent", text: "It no longer links systems" },
  breachseal: { eyebrow: "Incursion", title: "The breach is sealed", text: "It returns to the reinforcements" },
  sever: {
    eyebrow: "Sever",
    title: "The wormholes are cut",
    text: "Wormholes in this system have no effect during movement",
  },
};

const RALNEL_CAPTIONS: Record<RalNelFx, { eyebrow: string; title: string; text: string }> = {
  survival: {
    eyebrow: "Survival Instinct",
    title: "Ships answer the alarm",
    text: "Moved in from an adjacent system",
  },
  dispatch: {
    eyebrow: "Last Dispatch",
    title: "A parting shot",
    text: "The retreating flagship destroys a ship without SUSTAIN DAMAGE",
  },
};

/** The eyebrow / title / detail of one key moment. */
export function keyMomentCaption(
  moment: KeyMoment,
  names: KeyMomentCaptionNames = {},
): KeyMomentCaption {
  const planet = (id: string) => names.planetName?.(id) ?? id;
  const owner = names.ownerName ?? "";
  switch (moment.kind) {
    case "hero":
      return {
        eyebrow: "Hero unleashed",
        title: names.leaderName?.(moment.leaderId) ?? moment.leaderId,
        detail: owner,
      };
    case "custodians":
      return {
        eyebrow: "Mecatol Rex",
        title: "The Custodians stand down",
        detail: "Custodians token removed · +1 victory point",
      };
    case "fracture":
      return moment.via
        ? { eyebrow: "Al'raith Ix Ianovar", title: "The Fracture", detail: "enters play without a roll" }
        : { eyebrow: "Thunder's Edge", title: "The Fracture", detail: "has entered play" };
    case "breakthrough":
      return {
        eyebrow: "Breakthrough",
        title: names.breakthroughName?.(moment.breakthroughId) ?? "Breakthrough",
        detail: owner,
      };
    case "converter":
      return {
        eyebrow: "Relic",
        title: names.relicName ?? "Stellar Converter",
        detail: `${planet(moment.planet)} is destroyed`,
      };
    case "wormhole": {
      const token = isCreussWormholeToken(moment.token);
      const raw = wormholeRawName(moment.token, names);
      return {
        eyebrow: "Creuss wormhole",
        title: token ? raw : raw.replace(/ token$/, ""),
        detail: !token
          ? "Moves with the ship"
          : moment.from
            ? "Moved to a new system"
            : "Opened in a system",
      };
    }
    case "tether":
      return {
        eyebrow: "Empyrean breakthrough",
        title: "Void Tether",
        detail: `${moment.from ? "Moved to a new border" : "Placed on a border"} — other players no longer treat these systems as adjacent`,
      };
    case "tide":
      return {
        eyebrow: "Oceanbound",
        title: moment.card ? planet(moment.card) : "Coexistence",
        detail: `Coexisting on ${planet(moment.planet)}`,
      };
    case "dive":
      return {
        eyebrow: "Eanautic",
        title: "Returns home",
        detail: "The mech and its infantry dive back to their home system",
      };
    case "crimson": {
      const caption = CRIMSON_CAPTIONS[moment.fx];
      // A breach that OPENED already active reads with the ignite line (the stage's
      // original `placed` logic); inactive it does not link systems yet.
      const text =
        moment.fx === "breachopen"
          ? moment.side === "active"
            ? CRIMSON_CAPTIONS.breachignite.text
            : "Inactive: it does not link systems yet"
          : caption.text;
      return { eyebrow: caption.eyebrow, title: caption.title, detail: text };
    }
    case "ralnel": {
      const caption = RALNEL_CAPTIONS[moment.fx];
      return { eyebrow: caption.eyebrow, title: caption.title, detail: caption.text };
    }
    case "obsidian": {
      const base = "Every plot is revealed · marionette strings to each puppeted home";
      const suffix =
        moment.puppets.length > 0
          ? ` · ${moment.puppets.length} puppet${moment.puppets.length > 1 ? "s" : ""} on the strings`
          : "";
      return { eyebrow: "The Blade's Orchestra", title: "The puppets take the stage", detail: base + suffix };
    }
    case "signature": {
      const tail = moment.ability.split(":").pop() ?? moment.ability;
      const name = moment.boardMark === "icon" ? getBreakthroughData("bastionbt")?.name
        : moment.boardMark === "mirrorswap" ? getLeaderById("crimsonagent")?.name
        : moment.ability.startsWith("technologies:") ? getTechData(tail)?.name
        : moment.ability.startsWith("breakthroughs:") ? getBreakthroughData(tail)?.name
        : undefined;
      return {
        eyebrow: "Signature ability",
        title: name ?? tail.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
        detail: isCrimsonTargetMoment(moment) ? "" : owner,
      };
    }
  }
}

/** The wormhole's raw display name through the caller's resolver (the token id when none). */
function wormholeRawName(token: string, names: KeyMomentCaptionNames): string {
  return names.wormholeName?.(token) ?? token;
}
