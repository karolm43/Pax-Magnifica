import type { ReactNode } from "react";
import type {
  Activity,
  ActivityFact,
  ActivityKind,
  ActivityPlayer,
} from "@/api/useBoardEditor";
import type { ActivityFactType } from "@/entities/data/activity.gen";
import { getExploration } from "@/entities/lookup/explorations";
import {
  describeEffectScope,
  prettifyId,
  resolveAgendaName,
  resolveEffectName,
  resolveCardName,
  resolveObjectiveName,
  resolvePlanetName,
  resolveSystemName,
  resolveTechName,
  resolveUnitName,
} from "../GameEventPanel/eventFormatting";
import { getLeaderById } from "@/entities/lookup/leaders";
import { getRelicCopyData } from "@/entities/lookup/relics";
import { getAgenda } from "@/entities/lookup/agendas";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { promissoryNotes } from "@/entities/data/promissoryNotes";
import { Named, hintFor, plotName, type NamedKind } from "./Named";
import { phaseName } from "./activityTree";

/** Faction names that can appear mid-game by a flip (RULES.md 62.30). */
const FACTION_NAMES: Record<string, string> = {
  firmament: "The Firmament",
  obsidian: "The Obsidian",
};
import { isCreussWormholeToken, wormholeTokenName } from "@/entities/lookup/wormholeTokens";
import { SEVER_TOKEN, tetherBorder } from "../KeyMoments/keyMoments";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";

export type ActivityContext = {
  players: Record<string, ActivityPlayer>;
  systemName: (position: string) => string;
  /** Planets of a system with resources/influence, for the hover hint. */
  systemHint: (position: string) => string;
  strategyCardIdMap?: Record<number, string>;
};

export type DescribedFact = {
  key: string;
  type: ActivityFactType;
  tone: "good" | "bad" | "info" | "card";
  text: ReactNode;
};

/** What ``describeFact`` returns before the caller stamps the fact type. */
type RawDescribedFact = Omit<DescribedFact, "type">;

export type Described = {
  /** Comma-separated rgb triplet (e.g. "239, 68, 68") used as `--ek`. */
  tone: string;
  headline: ReactNode;
  facts: DescribedFact[];
  /** Keys of the facts the headline already says; the short Activity hides them. */
  named: readonly string[];
  /** The short Activity's lines: one line per explored planet (T-0926); `facts` keep every fact. */
  short: DescribedFact[];
};

const KIND_TONE: Record<ActivityKind, string> = {
  turn: "var(--gd-gray)",
  strategy: "var(--gd-purple)",
  tactical: "var(--gd-blue)",
  combat: "var(--gd-red)",
  economy: "var(--gd-cyan)",
  scoring: "var(--gd-green)",
  exploration: "var(--gd-teal)",
  misc: "var(--gd-yellow)",
  godmode: "var(--gd-orange)",
};

export function playerName(ctx: ActivityContext, id: string | null): string {
  if (!id) return "Someone";
  const p = ctx.players[id];
  if (!p) return prettifyId(id);
  if (p.faction_name?.trim()) return p.faction_name.trim();
  if (p.display_name.trim()) return p.display_name.trim();
  return p.faction ? prettifyId(p.faction) : prettifyId(id);
}

/** What an agenda can elect besides a player, For/Against and a strategy card. */
const OUTCOME_KINDS: readonly NamedKind[] = ["planet", "agenda", "objective", "tech"];

/**
 * An agenda outcome: a player, For/Against, or the elected component (planet, strategy card by its
 * initiative, law, objective, technology) with its description. A trait or a token pool is a word.
 */
function agendaOutcomeName(ctx: ActivityContext, outcome: string | null): ReactNode {
  if (!outcome) return "an outcome";
  if (ctx.players[outcome]) return name(ctx, outcome);
  if (outcome === "for" || outcome === "against") return prettifyId(outcome);
  if (/^\d+$/.test(outcome)) return strategyCard(ctx, outcome);
  const kind = OUTCOME_KINDS.find((k) => hintFor(k, outcome));
  return kind ? <Named kind={kind} id={outcome} /> : resolvePlanetName(outcome);
}

function strategyCardName(ctx: ActivityContext, initiative: string | null) {
  if (!initiative) return "a strategy card";
  const n = Number(initiative);
  const card = Number.isFinite(n)
    ? getStrategyCardByInitiative(n, ctx.strategyCardIdMap)
    : undefined;
  return card?.name ?? `Strategy ${initiative}`;
}

/** A strategy card by its initiative, with its primary and secondary on hover. */
function strategyCard(ctx: ActivityContext, initiative: string | null): ReactNode {
  return (
    <Named
      kind="strategy"
      id={initiative ?? ""}
      idMap={ctx.strategyCardIdMap}
      name={strategyCardName(ctx, initiative)}
    />
  );
}

/** A unit type with its stats on hover, worded as in the feed ("Cruiser", never an upgrade's name). */
function unitName(value: string | null, count = 1): ReactNode {
  return <Named kind="unit" id={value ?? ""} name={unitPlural(resolveUnitName(value ?? ""), count)} />;
}

function exploreCardName(id: string | null): string {
  if (!id) return "an exploration card";
  return getExploration(id)?.name ?? prettifyId(id);
}

/** Shared unit plural rule: "2 cruisers", "1 carrier", "3 infantry". */
function unitPlural(name: string, count: number): string {
  return /(infantry|s)$/i.test(name) || Math.abs(count) <= 1 ? name : `${name}s`;
}

function unitNoun(value: string, count: number): string {
  return unitPlural(resolveUnitName(value).toLowerCase(), count);
}

/** "1 action card", "2 action cards": cards of a hand by their public kind. */
function handCards(kind: string | null, count: number): string {
  const cards = HAND_NAME[kind ?? ""] ?? "cards";
  return Math.abs(count) === 1 ? cards.slice(0, -1) : cards;
}

/** "2 cruisers, 1 carrier" - counts by unit type from a set of facts (T-0274), each name a hoverable `Named` (T-0585). */
function unitList(facts: ActivityFact[], types: readonly string[]): ReactNode | null {
  const counts = new Map<string, number>();
  for (const fact of facts) {
    const n = fact.delta ?? 0;
    if (!fact.value || n <= 0 || !types.includes(fact.type)) continue;
    counts.set(fact.value, (counts.get(fact.value) ?? 0) + n);
  }
  if (counts.size === 0) return null;
  return (
    <>
      {[...counts.entries()].map(([unit, n], index) => (
        <span key={unit}>
          {index > 0 ? ", " : ""}
          {n} <Named kind="unit" id={unit}>{unitNoun(unit, n)}</Named>
        </span>
      ))}
    </>
  );
}

const SKIPPED_STEP: Record<string, string> = {
  SPACE_COMBAT: "battle",
  INVASION: "invasion",
  PRODUCTION: "production",
};

const SHIPS_MOVED: Record<string, string> = {
  not_moved: "No ships moved.",
  none_arrived: "No ships arrived.",
};

/** What a finished tactical action left out (T-0881): "No ships moved. No invasion or production." */
export function tacticalFinishedText(fact: Pick<ActivityFact, "value" | "detail">): string {
  const skipped = (fact.detail ?? "").split(",").flatMap((step) => SKIPPED_STEP[step] ?? []);
  const last = skipped.pop();
  return [
    SHIPS_MOVED[fact.value ?? ""] ?? "Ships moved.",
    last && `No ${skipped.length > 0 ? `${skipped.join(", ")} or ` : ""}${last}.`,
  ].filter(Boolean).join(" ");
}

/** Faction display name from the flip table, else a prettified id. */
function factionLabel(id: string | null | undefined): string {
  return id ? FACTION_NAMES[id] ?? prettifyId(id) : "";
}

/** The promissory note with this alias, if any. */
function findPromissoryNote(id: string) {
  return promissoryNotes.find((n) => n.alias === id);
}

/** A named system node with its planet hover hint, or null when no position is known. */
function systemNode(ctx: ActivityContext, position: string | null | undefined): ReactNode {
  if (!position) return null;
  return (
    <Named kind="system" id={position} name={ctx.systemName(position)} systemText={ctx.systemHint(position)} />
  );
}

/** Component categories the engine sends: a reference prefix (`leaders:<id>`) or an entry's kind. */
const REF_KINDS: Record<string, NamedKind> = {
  leaders: "leader",
  leader: "leader",
  abilities: "ability",
  ability: "ability",
  breakthroughs: "breakthrough",
  breakthrough: "breakthrough",
  technologies: "tech",
  technology: "tech",
  relics: "relic",
  relic: "relic",
  action_cards: "actionCard",
  action_card: "actionCard",
  promissory_notes: "promissory",
  agendas: "agenda",
  units: "unit",
  unit: "unit",
  planets: "planet",
};

/** Lookups tried for an id without a usable category (T-0274), in this order. */
const PROBED_KINDS: readonly NamedKind[] = [
  "leader",
  "ability",
  "actionCard",
  "tech",
  "breakthrough",
  "relic",
  "unit",
];

/**
 * The one way the feed names a component (T-0907): any reference the engine sends - `leaders:<id>`,
 * `leaders:<id>:die`, `planet:<id>`, or a bare id with its ``kind`` - becomes a name with its
 * description. ``via`` = the leader that only borrowed the text (Ssruu).
 */
function component(ref: string, kind?: string | null, via?: string | null): ReactNode {
  const [category = "", tail] = ref.split(":");
  const id = tail || ref;
  if (category === "planet" && tail) {
    const legendary = hintFor("legendary", id);
    return <Named kind={legendary ? "legendary" : "planet"} id={id} />;
  }
  const known = REF_KINDS[tail ? category : (kind ?? "")];
  const found = known && hintFor(known, id) ? known : PROBED_KINDS.find((k) => hintFor(k, id));
  if (found) return <Named kind={found} id={id} via={via} />;
  // No static entry (an old save): a category still gives a readable name, a bare id none.
  return <i>{tail || kind ? resolveEffectName(ref) : "a component"}</i>;
}

/** Gracz w opisie zdarzenia: logo frakcji w obwódce koloru + nazwa w jego kolorze (``PlayerTag``). */
function name(ctx: ActivityContext, id: string | null): ReactNode {
  const p = id ? ctx.players[id] : undefined;
  if (!id || !p) return <b>{playerName(ctx, id)}</b>;
  return (
    <PlayerTag
      playerId={id}
      size={14}
      known={{ name: playerName(ctx, id), faction: p.faction, color: p.color }}
    />
  );
}

/**
 * Grouped passers of a closed reaction pause (T-0333): "<names> passed" plus the pause
 * label. One fact per passer carries the same ``detail`` (the label); the first fact of a
 * group renders the whole line, the rest are suppressed by the caller. Names go through
 * the same ``name`` helper as every neighbouring entry; nothing says how a pass arose.
 * When the whole table passed (or all but one, usually the player the pause is about) the line
 * says just that, and unfolds to the names (T-0867).
 */
function reactionsPassedLine(
  ctx: ActivityContext,
  playerIds: string[],
  label: string | null | undefined,
): ReactNode {
  const names = playerIds.map((pid, i) => (
    <span key={pid}>
      {i > 0 ? ", " : ""}
      {name(ctx, pid)}
    </span>
  ));
  const table = Object.keys(ctx.players);
  const missing = table.filter((pid) => !playerIds.includes(pid));
  if (table.length > 2 && missing.length < 2)
    return (
      <details>
        <summary>
          Everyone {missing[0] ? <>but {name(ctx, missing[0])} </> : null}passed
          {label ? <> · {label}</> : null}
        </summary>
        {names}
      </details>
    );
  return (
    <>
      {names} passed
      {label ? <> · {label}</> : null}
    </>
  );
}

/**
 * Nazwa bitwy do feedu: „Space battle of <system>" / „Ground battle for <planeta>".
 * ``subject`` = "space" albo id planety, ``detail`` = pozycja systemu (starsze wpisy: brak).
 */
function battleName(a: Activity, ctx: ActivityContext): ReactNode {
  const where = a.subject;
  if (where && where !== "space") {
    return (
      <>
        Ground battle for <Named kind="planet" id={where} name={resolvePlanetName(where)} />
      </>
    );
  }
  if (!a.detail) return <>Space battle</>;
  return (
    <>
      Space battle of{" "}
      <Named kind="system" id={a.detail} name={ctx.systemName(a.detail)} systemText={ctx.systemHint(a.detail)} />
    </>
  );
}

/** System z pola ``detail`` (wpisy inwazji / Space Cannon) jako nazwany węzeł. */
function detailSystem(a: Activity, ctx: ActivityContext): ReactNode {
  if (!a.detail) return <i>the active system</i>;
  return <Named kind="system" id={a.detail} name={ctx.systemName(a.detail)} systemText={ctx.systemHint(a.detail)} />;
}

/** Fate of a card the engine revealed and resolved itself (``core.card_reveal``). */
const REVEAL_OUTCOME: Record<string, string> = {
  relic_fragment: "gained as a relic fragment",
  discarded: "discarded",
  drawn: "drawn",
};

/** English text of a reveal outcome (unknown keys prettified, never raw). */
export function revealOutcomeText(outcome: string | null | undefined): string {
  if (!outcome) return "revealed";
  return REVEAL_OUTCOME[outcome] ?? prettifyId(outcome).toLowerCase();
}

/** A ``<kind>:<id>`` reveal source resolved from the catalog. */
export function revealSource(
  value: string | null | undefined,
): { kind: string; id: string; name: string } | null {
  if (!value) return null;
  const [kind, id = ""] = value.split(":");
  const name =
    kind === "action_card"
      ? resolveCardName("CARD_PLAY_ACTION_CARD", id)
      : kind === "leaders"
        ? getLeaderById(id)?.name ?? prettifyId(id)
        : prettifyId(id || kind);
  return name ? { kind, id, name } : null;
}

/** Where an exploration reveal happened: " on <planet>", or " in <system>" for a frontier
 *  (position only). Absent on old facts and engine reveals - renders nothing then. */
function revealPlace(fact: ActivityFact, ctx: ActivityContext): ReactNode {
  if (fact.planet) {
    return (
      <>
        {" "}on <Named kind="planet" id={fact.planet} name={resolvePlanetName(fact.planet)} />
      </>
    );
  }
  if (fact.position) {
    return (
      <>
        {" "}in{" "}
        <Named kind="system" id={fact.position} name={ctx.systemName(fact.position)} systemText={ctx.systemHint(fact.position)} />
      </>
    );
  }
  return null;
}

/** "2 cruisers" - a counted unit type (the same plural rule as ``unitList``), hoverable via `Named` (T-0585). */
function unitCount(delta: number, value: string): ReactNode {
  const n = Math.abs(delta);
  return (
    <>
      {n} <Named kind="unit" id={value}>{unitNoun(value, n)}</Named>
    </>
  );
}

/** "2 infantry, 1 space dock" - the starting placement of one home planet (T-0593). */
function placementUnits(units: Record<string, number> | null | undefined): ReactNode {
  const entries = Object.entries(units ?? {}).filter(([, n]) => n > 0);
  return entries.map(([type, n], index) => (
    <span key={type}>
      {index > 0 ? ", " : ""}
      {unitCount(n, type)}
    </span>
  ));
}

/**
 * Priority tier of a fact when a generic ``update`` entry is headed by its main fact
 * (T-0404). Lower wins; within a tier the engine's own fact order decides, so the
 * first meaningful fact of the winning tier names the entry:
 * 0 - impersonal table events that ARE the event (phase, Speaker, winner, …);
 * 1 - named components/objectives (tech, cards, relics, laws, strategy cards, …);
 * 2 - board control and positions (planets, units, moves, landings, tokens);
 * 3 - resource deltas (VP, trade goods, commodities, command tokens, hand);
 * 4 - everything else, headed by its own fact line (see ``updateHeadline``).
 */
function factTier(type: string): number {
  switch (type) {
    case "phase_started":
    case "speaker":
    case "winner":
    case "eliminated":
    case "custodians_removed":
    case "custodians_returned":
    case "custodians_placed":
    case "deck_reshuffled":
    case "battle_result":
    case "planet_destroyed":
    case "frontier_tokens":
      return 0;
    case "tech":
    case "tech_lost":
    case "tech_exhausted":
    case "tech_readied":
    case "action_card":
    case "action_card_discarded":
    case "action_card_taken":
    case "action_card_revealed":
    case "queued_played":
    case "promissory_in_play":
    case "promissory_traded":
    case "objective_scored":
    case "secret_scored":
    case "objective_revealed":
    case "agenda":
    case "law_enacted":
    case "law_repealed":
    case "agenda_placement":
    case "explore_card":
    case "card_revealed":
    case "relic_fragment":
    case "frontier_card":
    case "relic":
    case "breakthrough_unlocked":
    case "strategy_card_gained":
    case "strategy_card_returned":
    case "strategy_card_exhausted":
    case "strategy_card_readied":
    case "leader":
    case "leader_tg":
    case "effect":
    case "legendary_ability":
    case "tarrock_result":
    case "ability_used":
    case "executive_agenda":
    case "laws_blanked":
    case "commodities_as_tg":
    case "votes_moved":
    case "overrule_performed":
      return 1;
    case "planet_gained":
    case "planet_lost":
    case "planet_exhausted":
    case "units":
    case "moved":
    case "landed":
    case "repaired":
    case "system_token":
    case "setup_placement":
      return 2;
    case "vp":
    case "tg":
    case "commodities":
    case "cc":
    case "hand":
      return 3;
    default:
      return 4;
  }
}

/**
 * One DS legendary ability use (T-0551, R60 60.7), without the actor: the planet whose
 * card was exhausted and its ability name (T-0602, from the variant planet lookup) name
 * the line; the fact's systems say where it landed. ``used Fractal Gate (Domna): moved
 * 1 cruiser from … to …``; without a resolved ability name (official game, stale data)
 * the old ``used Domna: …`` line stays.
 */
function legendaryAbilityText(fact: ActivityFact, ctx: ActivityContext): ReactNode {
  const planetId = fact.value ?? "";
  const planetName = resolvePlanetName(planetId);
  // Same source as the hover hint so the line and the tooltip cannot drift (T-0602).
  const abilityName = hintFor("legendary", planetId)?.name;
  const used = abilityName ? (
    <>
      used <Named kind="legendary" id={planetId} name={abilityName} /> ({planetName})
    </>
  ) : (
    <>
      used <Named kind="planet" id={planetId} name={planetName} />
    </>
  );
  const ship = unitCount(1, fact.detail ?? "cruiser");
  if (fact.value === "echo") {
    return (
      <>
        {used}: placed a frontier token
        {fact.position && <> in {systemNode(ctx, fact.position)}</>}
      </>
    );
  }
  if (fact.value === "domna") {
    return (
      <>
        {used}: moved {ship}
        {fact.source_position && <> from {systemNode(ctx, fact.source_position)}</>}
        {fact.position && <> to {systemNode(ctx, fact.position)}</>}
      </>
    );
  }
  if (fact.value === "prism") {
    // detail = "<purged tech>|<gained tech>" (T-0552).
    const [purged, gained] = (fact.detail ?? "").split("|");
    return (
      <>
        {used}: purged{" "}
        {purged ? <Named kind="tech" id={purged} name={resolveTechName(purged)} /> : "a technology"}
        {gained && (
          <>
            {" "}and gained{" "}
            <Named kind="tech" id={gained} name={resolveTechName(gained)} />
          </>
        )}
      </>
    );
  }
  if (fact.value === "tarrock") {
    // The prediction is made aloud (R60 60.7): the feed names the predicted outcome.
    return (
      <>
        {used}: predicted {agendaOutcomeName(ctx, fact.detail)}
      </>
    );
  }
  return (
    <>
      {used}: placed {ship}
      {fact.position && <> in {systemNode(ctx, fact.position)}</>}
    </>
  );
}

/**
 * T-0651 (PAX Hack Election): the card's player moves all of the voter's votes. The card
 * fact names the player who played Hack Election; the entry actor is the fallback.
 */
function votesMovedHeadline(fact: ActivityFact, a: Activity, ctx: ActivityContext): ReactNode {
  const playedBy = a.facts.find((f) => f.type === "action_card" && f.player_id)?.player_id;
  const moverId = playedBy ?? a.actor_id;
  const mover = moverId ? name(ctx, moverId) : null;
  const voter = fact.player_id && fact.player_id !== moverId ? name(ctx, fact.player_id) : null;
  const count = Math.abs(fact.delta ?? 0);
  const votes = voter
    ? <>all {count} of {voter}'s vote{count === 1 ? "" : "s"}</>
    : <>all {count} vote{count === 1 ? "" : "s"}</>;
  return (
    <>
      {mover && <>{mover} </>}moved {votes} from{" "}
      {agendaOutcomeName(ctx, fact.detail)} to {agendaOutcomeName(ctx, fact.value)}
    </>
  );
}

/**
 * Headline phrasing for one fact of a generic ``update`` entry (T-0404), or ``null``
 * when the fact carries nothing headline-worthy (no value/delta to name). The subject
 * is the fact's own player, else the entry actor, always through ``name()``; the
 * object is always the resolved name, never a raw id. Wording mirrors the fact lines
 * in ``describeFact`` so the headline and its first line agree.
 */
function debtFactText(fact: ActivityFact, ctx: ActivityContext): ReactNode {
  const delta = fact.delta ?? 0;
  const count = Math.abs(delta);
  const kind = fact.detail === "commodities" ? "commodity" : "trade good";
  const holder = fact.value ? playerName(ctx, fact.value) : "the other player";
  return (
    <>
      {delta > 0 ? "gave" : "returned"} {count} {kind} debt token{count === 1 ? "" : "s"}
      {delta > 0 ? <> to {holder}</> : <> from {holder}</>}
    </>
  );
}

/** "promised Bob: I will not attack you" - the public text of a promise card (R47 47.9). */
function promiseFactText(fact: ActivityFact, ctx: ActivityContext): ReactNode {
  const holder = fact.value ? playerName(ctx, fact.value) : "the other player";
  return <>promised {holder}: {fact.detail}</>;
}

function explicitFactHeadline(fact: ActivityFact, a: Activity, ctx: ActivityContext): ReactNode | null {
  const whoId = fact.player_id ?? a.actor_id;
  const who = whoId ? name(ctx, whoId) : null;
  const withWho = (node: ReactNode): ReactNode => (who ? <>{who} {node}</> : node);
  const delta = fact.delta ?? 0;
  const gainLose = (one: string, many: string): ReactNode =>
    <>{delta > 0 ? "gained" : "lost"} {Math.abs(delta)} {Math.abs(delta) === 1 ? one : many}</>;
  switch (fact.type) {
    case "phase_started":
      return fact.detail
        ? <>Round {fact.detail} begins</>
        : fact.value
          ? <>{phaseName(fact.value)} phase begins</>
          : null;
    case "speaker":
      return who ? <>{who} became Speaker</> : null;
    case "winner":
      return who ? <>{who} won the game</> : null;
    case "eliminated": {
      const label =
        fact.detail ||
        (fact.value ? prettifyId(fact.value) : whoId ? playerName(ctx, whoId) : null);
      return label ? <><b>{label}</b> was eliminated from the game</> : null;
    }
    case "custodians_removed":
      return <>The Custodians token was removed from Mecatol Rex</>;
    case "custodians_returned":
      return <>The Custodians token returned to Mecatol Rex - the landing was abandoned and the influence refunded</>;
    case "custodians_placed":
      return <>The Custodians token is placed on Mecatol Rex</>;
    case "setup_placement":
      return fact.value
        ? withWho(
            <>
              placed {placementUnits(fact.units)} on{" "}
              <Named kind="planet" id={fact.value} name={resolvePlanetName(fact.value)} />
            </>,
          )
        : null;
    case "deck_reshuffled":
      return fact.value ? <>The {fact.value} discard pile was shuffled into a new deck</> : null;
    case "battle_result":
      return <>{fact.detail === "winner" ? "Victory" : "Draw"} after {delta} round{delta === 1 ? "" : "s"}</>;
    case "planet_destroyed":
      return fact.value
        ? <><Named kind="planet" id={fact.value} name={resolvePlanetName(fact.value)} /> was destroyed</>
        : null;
    case "frontier_tokens":
      return <>{delta} frontier token{delta === 1 ? "" : "s"} placed in systems without planets</>;
    case "tech":
      return fact.value
        ? withWho(<>researched <Named kind="tech" id={fact.value} name={resolveTechName(fact.value)} /></>)
        : null;
    case "tech_lost":
      return fact.value
        ? withWho(<>returned <Named kind="tech" id={fact.value} name={resolveTechName(fact.value)} /> to the deck</>)
        : null;
    case "tech_exhausted":
      return fact.value
        ? withWho(<>exhausted <Named kind="tech" id={fact.value} name={resolveTechName(fact.value)} /></>)
        : null;
    case "tech_readied":
      return fact.value
        ? withWho(<>readied <Named kind="tech" id={fact.value} name={resolveTechName(fact.value)} /></>)
        : null;
    case "action_card": {
      if (!fact.value) return null;
      const card = <Named kind="actionCard" id={fact.value} name={resolveCardName("CARD_PLAY_ACTION_CARD", fact.value)} />;
      return fact.player_id ? <>{name(ctx, fact.player_id)} played {card}</> : <>Action card: {card}</>;
    }
    case "action_card_discarded":
      return fact.value
        ? withWho(<>discarded <Named kind="actionCard" id={fact.value} name={resolveCardName("CARD_PLAY_ACTION_CARD", fact.value)} /></>)
        : null;
    case "action_card_taken":
      return fact.value
        ? withWho(<>took <Named kind="actionCard" id={fact.value} name={resolveCardName("CARD_PLAY_ACTION_CARD", fact.value)} /> from the discard pile</>)
        : null;
    case "action_card_revealed":
      return fact.value
        ? withWho(<>revealed <Named kind="actionCard" id={fact.value} name={resolveCardName("CARD_PLAY_ACTION_CARD", fact.value)} /> from their hand</>)
        : null;
    case "queued_played": {
      // Same resolution naming as the fact line (T-0353).
      if (!fact.value) return null;
      if (fact.detail === "promissory") {
        return withWho(<>played note <Named kind="promissory" id={fact.value} /></>);
      }
      if (fact.detail === "component") {
        const id = fact.value.split(":").slice(1).join(":") || fact.value;
        return withWho(<>used {component(id, null, fact.via)}</>);
      }
      const card = <Named kind="actionCard" id={fact.value} name={resolveCardName("CARD_PLAY_ACTION_CARD", fact.value)} />;
      return fact.player_id ? <>{name(ctx, fact.player_id)} played {card}</> : <>Action card: {card}</>;
    }
    case "promissory_in_play":
      return fact.value
        ? withWho(<>played note <Named kind="promissory" id={fact.value} /></>)
        : null;
    case "promissory_traded":
      if (fact.value) {
        return withWho(<>traded note <Named kind="promissory" id={fact.value} /></>);
      }
      return who ? <>{who} traded a promissory note (kept face down)</> : <>A promissory note changed hands (kept face down)</>;
    case "objective_scored":
      return fact.value
        ? withWho(<>scored <Named kind="objective" id={fact.value} name={resolveObjectiveName(fact.value)} /></>)
        : null;
    case "secret_scored":
      return fact.value
        ? withWho(<>scored secret <Named kind="objective" id={fact.value} name={resolveObjectiveName(fact.value)} /></>)
        : null;
    case "objective_revealed":
      return fact.value
        ? <>Objective revealed: <Named kind="objective" id={fact.value} name={resolveObjectiveName(fact.value)} /></>
        : null;
    case "agenda":
      return fact.value
        ? <>Agenda: <Named kind="agenda" id={fact.value} name={resolveAgendaName(fact.value)} /></>
        : null;
    case "votes_moved":
      return votesMovedHeadline(fact, a, ctx);
    case "overrule_performed": {
      const ability = fact.detail === "primary" ? "primary" : "secondary";
      return withWho(
        <>performed the {ability} ability of {strategyCard(ctx, fact.value)}</>,
      );
    }
    case "law_enacted":
      return fact.value
        ? <>Law in play: <Named kind="agenda" id={fact.value} name={resolveAgendaName(fact.value)} />{fact.detail && <> ({agendaOutcomeName(ctx, fact.detail)})</>}</>
        : null;
    case "law_repealed":
      return fact.value
        ? <>Law repealed: <Named kind="agenda" id={fact.value} name={resolveAgendaName(fact.value)} /></>
        : null;
    case "agenda_placement": {
      const count = delta || 1;
      return withWho(<>placed {count} agenda card{count === 1 ? "" : "s"} on the {fact.value === "bottom" ? "bottom" : "top"} of the deck (faces hidden)</>);
    }
    case "explore_card":
      return fact.value
        ? withWho(<>revealed <Named kind="explore" id={fact.value} name={exploreCardName(fact.value)} />{revealPlace(fact, ctx)}{fact.detail && <> ({prettifyId(fact.detail)})</>}</>)
        : null;
    case "card_revealed":
      return fact.value
        ? withWho(<>revealed <Named kind="explore" id={fact.value} name={exploreCardName(fact.value)} />{revealPlace(fact, ctx)} — {revealOutcomeText(fact.detail)}</>)
        : null;
    case "relic_fragment":
      return fact.value
        ? withWho(<>kept fragment <Named kind="explore" id={fact.value} name={exploreCardName(fact.value)} /></>)
        : null;
    case "frontier_card":
      return fact.value
        ? withWho(<>kept <Named kind="explore" id={fact.value} name={exploreCardName(fact.value)} /></>)
        : null;
    case "relic": {
      if (!fact.value) return null;
      const verb =
        fact.detail === "placed"
          ? "placed"
          : fact.detail === "purged"
            ? "purged"
            : fact.detail === "lost"
              ? "lost"
              : fact.detail === "exhausted"
                ? "exhausted"
                : fact.detail === "ready"
                  ? "readied"
                  : "gained";
      return withWho(
        <>
          {verb} relic{" "}
          <Named kind="relic" id={fact.value} name={getRelicCopyData(fact.value, fact.copy_number)?.name} />
          {fact.detail === "placed" ? " next to the board" : null}
        </>,
      );
    }
    case "breakthrough_unlocked": {
      const breakthrough = fact.value ? getBreakthroughData(fact.value) : undefined;
      return breakthrough
        ? withWho(<>unlocked {component(`breakthroughs:${breakthrough.alias}`)}</>)
        : withWho(<>unlocked their breakthrough</>);
    }
    case "strategy_card_gained":
      return withWho(<>took {strategyCard(ctx, fact.value)}</>);
    case "strategy_card_returned":
      return withWho(<>put back {strategyCard(ctx, fact.value)}</>);
    case "strategy_card_exhausted":
      return withWho(<>exhausted {strategyCard(ctx, fact.value)}{fact.detail === "trade_goods" && <> (its trade goods returned to the supply)</>}</>);
    case "strategy_card_readied":
      return withWho(<>readied {strategyCard(ctx, fact.value)}</>);
    case "leader_tg": {
      if (!fact.value) return null;
      const leader = <Named kind="leader" id={fact.value} name={getLeaderById(fact.value)?.name ?? prettifyId(fact.value)} />;
      return delta > 0
        ? withWho(<>placed {delta} trade good{delta === 1 ? "" : "s"} on {leader}</>)
        : withWho(<>took {-delta} trade good{delta === -1 ? "" : "s"} off {leader}</>);
    }
    case "leader": {
      if (!fact.value) return null;
      const leader = <Named kind="leader" id={fact.value} name={getLeaderById(fact.value)?.name ?? prettifyId(fact.value)} />;
      const status = <>{leader} is now {fact.detail ?? "updated"}</>;
      return who ? <>{who}: {status}</> : status;
    }
    case "effect":
      return fact.value
        ? withWho(<>used {component(fact.value, null, fact.via)}{fact.detail && <> (active for {describeEffectScope(fact.detail)})</>}</>)
        : null;
    case "ability_used":
      return fact.value
        ? withWho(<>used {component(fact.value, null, fact.via)}{fact.detail && <>: {fact.detail}</>}</>)
        : null;
    case "legendary_ability":
      return fact.value ? withWho(legendaryAbilityText(fact, ctx)) : null;
    case "tarrock_result":
      // T-0552 (R60 60.7): delta 1 = the prediction matched (a secret objective was drawn).
      return withWho(
        delta === 1 ? (
          <>{component("planet:tarrock")} prediction {agendaOutcomeName(ctx, fact.detail)} was correct: drew a secret objective</>
        ) : (
          <>{component("planet:tarrock")} prediction {agendaOutcomeName(ctx, fact.detail)} was wrong</>
        ),
      );
    case "executive_agenda":
      return fact.value
        ? withWho(<>put <Named kind="agenda" id={fact.value} name={resolveAgendaName(fact.value)} /> to an immediate vote ({component("technologies:executiveorder")}) and acts as the speaker</>)
        : null;
    case "laws_blanked":
      return fact.value
        ? withWho(<>used {component(fact.value, null, fact.via)}: every law is blank until the end of this turn</>)
        : null;
    case "commodities_as_tg":
      return fact.value
        ? withWho(<>may spend commodities as if they were trade goods for one payment ({component(fact.value, null, fact.via)})</>)
        : null;
    case "planet_gained":
      return fact.value
        ? withWho(<>gained <Named kind="planet" id={fact.value} name={resolvePlanetName(fact.value)} /></>)
        : null;
    case "planet_lost":
      return fact.value
        ? withWho(<>lost <Named kind="planet" id={fact.value} name={resolvePlanetName(fact.value)} /></>)
        : null;
    case "planet_exhausted":
      return fact.value
        ? withWho(<>exhausted <Named kind="planet" id={fact.value} name={resolvePlanetName(fact.value)} /></>)
        : null;
    case "units":
      return fact.value && delta !== 0
        ? withWho(<>{delta > 0 ? "gained" : "lost"} {unitCount(delta, fact.value)}</>)
        : null;
    case "moved":
      return fact.value && delta !== 0
        ? withWho(
            <>
              moved {unitCount(delta, fact.value)}
              {fact.detail && <> to <Named kind="system" id={fact.detail} name={ctx.systemName(fact.detail)} systemText={ctx.systemHint(fact.detail)} /></>}
            </>,
          )
        : null;
    case "landed":
      return fact.value && fact.detail && delta !== 0
        ? withWho(<>landed {unitCount(delta, fact.value)} on <Named kind="planet" id={fact.detail} name={resolvePlanetName(fact.detail)} /></>)
        : null;
    case "repaired": {
      if (!fact.value || delta === 0) return null;
      const where =
        fact.detail === "space"
          ? <>{fact.position ? `in ${ctx.systemName(fact.position)}` : "in space"}</>
          : fact.detail
            ? <>on <Named kind="planet" id={fact.detail} name={resolvePlanetName(fact.detail)} />{fact.position ? ` (${ctx.systemName(fact.position)})` : null}</>
            : null;
      return where ? withWho(<>repaired {unitCount(delta, fact.value)} {where}</>) : null;
    }
    case "system_token":
      return fact.value
        ? withWho(<>placed a command token in <Named kind="system" id={fact.value} name={ctx.systemName(fact.value)} systemText={ctx.systemHint(fact.value)} /></>)
        : null;
    case "vp":
      return delta !== 0 ? withWho(gainLose("VP", "VP")) : null;
    case "tg":
      return delta !== 0 ? withWho(gainLose("trade good", "trade goods")) : null;
    case "commodities":
      return delta !== 0 ? withWho(gainLose("commodity", "commodities")) : null;
    case "cc": {
      if (delta === 0) return null;
      const pool = CC_POOL[fact.value ?? ""] ?? "command";
      const n = Math.abs(delta);
      return withWho(<>{delta > 0 ? "gained" : "lost"} {n} {pool} command token{n === 1 ? "" : "s"}</>);
    }
    case "hand": {
      if (delta === 0) return null;
      return withWho(<>{delta > 0 ? "drew" : "lost"} {Math.abs(delta)} {handCards(fact.value, delta)}</>);
    }
    case "debt":
      if (delta === 0) return null;
      return withWho(debtFactText(fact, ctx));
    case "promise":
      return fact.detail ? withWho(promiseFactText(fact, ctx)) : null;
    default:
      return null;
  }
}

/**
 * Headline of a generic ``update`` entry, named from its facts (T-0404): the first
 * fact of the highest priority tier (see ``factTier``) that ``explicitFactHeadline``
 * can phrase; failing that, the first fact that produced a feed line, reused
 * verbatim; failing that, the prettified first fact type. ``null`` only when the
 * entry carries no fact at all - the caller keeps "State updated" for that case.
 * ``namedIndexes`` are the facts the headline already says.
 */
function updateHeadline(
  a: Activity,
  ctx: ActivityContext,
  factLines: (ReactNode | null)[],
): { node: ReactNode; namedIndexes: number[] } | null {
  if (a.facts.length === 0) return null;
  for (let tier = 0; tier <= 3; tier += 1) {
    for (const [index, fact] of a.facts.entries()) {
      if (factTier(fact.type) !== tier) continue;
      const use = fact.type === "leader" && fact.detail === "exhausted" ? leaderUse(a, fact.value) : undefined;
      const headline = explicitFactHeadline(use ?? fact, a, ctx);
      if (headline) {
        const namedIndexes = [index];
        const useIndex = use ? a.facts.indexOf(use) : -1;
        if (useIndex >= 0 && useIndex !== index) namedIndexes.push(useIndex);
        return { node: headline, namedIndexes };
      }
    }
  }
  for (const [index, line] of factLines.entries()) {
    if (line) return { node: line, namedIndexes: [index] };
  }
  return { node: <>{prettifyId(a.facts[0].type)}</>, namedIndexes: [] };
}

/** The use behind an exhausted leader: "used Ssruu (as Captain Mendosa)" says more than "Ssruu is
 *  now exhausted" (T-0907). Its own use first, else any (an old entry has no `via`). The note names
 *  the user, an effect the player it helps, so effects come second. */
function leaderUse(a: Activity, leader: string | null): ActivityFact | undefined {
  const uses = (["ability_used", "effect"] as const).flatMap((type) =>
    a.facts.filter((f) => f.type === type && f.value?.startsWith("leaders:")),
  );
  return uses.find((f) => (f.via ?? f.value?.split(":")[1]) === leader) ?? uses[0];
}

const loggedUnknownActivity = new Set<string>();

/**
 * Report a value that slipped past the generated vocabulary (e.g. an old save) in dev and tests.
 * Production stays quiet and renders the neutral fallback returned by the caller.
 */
function warnUnknownActivity(scope: "action" | "fact type", value: never): void {
  if (!import.meta.env.DEV) return;
  const key = `${scope}:${String(value)}`;
  if (loggedUnknownActivity.has(key)) return;
  loggedUnknownActivity.add(key);
  console.error(`Unknown activity ${scope}: ${String(value)}`);
}

/** The reveal an ``explore.resolve`` headline is about: its subject and result are the last outcome's. */
function subjectReveal(a: Activity): ActivityFact | undefined {
  return a.facts.filter((f) => f.type === "card_revealed" && f.value === a.subject).at(-1);
}

/** Does the exploration headline say this reveal? Not when the same card came up on another planet. */
function headlineSaysReveal(fact: ActivityFact, a: Activity): boolean {
  if ((fact.type !== "explore_card" && fact.type !== "card_revealed") || fact.value !== a.subject) return false;
  const planet = a.action === "explore.draw" ? a.detail : subjectReveal(a)?.planet;
  return !fact.planet || !planet || fact.planet === planet;
}

type HeadlineMark = (predicate: (fact: ActivityFact) => boolean) => void;

function headlineFor(
  a: Activity,
  ctx: ActivityContext,
  factLines: (ReactNode | null)[] = [],
): { node: ReactNode; namedIndexes: number[] } {
  const named = new Set<number>();
  const mark: HeadlineMark = (predicate) => {
    a.facts.forEach((fact, index) => {
      if (predicate(fact)) named.add(index);
    });
  };
  const node = headlineNode(a, ctx, factLines, mark);
  return { node, namedIndexes: [...named].sort((left, right) => left - right) };
}

function headlineNode(
  a: Activity,
  ctx: ActivityContext,
  factLines: (ReactNode | null)[],
  mark: HeadlineMark,
): ReactNode {
  const actor = name(ctx, a.actor_id);
  const target = name(ctx, a.target_id);
  const sys = a.subject ? ctx.systemName(a.subject) : "a system";
  const sysNode = a.subject ? (
    <Named kind="system" id={a.subject} name={sys} systemText={ctx.systemHint(a.subject)} />
  ) : (
    <i>{sys}</i>
  );
  switch (a.action) {
    case "game.start":
      return "The game begins";
    case "turn.undo":
      return <>{actor} undid their last step</>;
    case "seat_covered_by_bot":
      return <>{actor} is disconnected, so a bot is playing their seat</>;
    case "seat_returned":
      return <>{actor} is back and playing their own seat again</>;
    case "turn.end":
      return (
        <>
          {actor} ended their turn
          {a.target_id && <> · {target} is up</>}
        </>
      );
    case "turn.pass":
      return (
        <>
          {actor} passed
          {a.target_id && a.target_id !== a.actor_id && <> · {target} is up</>}
        </>
      );
    case "turn.next":
      return (
        <>
          Turn passes to {target}
        </>
      );
    case "phase.start":
      return <>{phaseName(a.subject ?? "")} phase begins</>;
    case "round.start":
      return <>Round {a.subject} begins</>;
    case "speaker.set":
      return <>{target} became Speaker</>;
    case "reactions.wait":
      return <>Someone asked for more time to react</>;
    case "reactions.window":
      return <>Reaction windows now last {a.subject} s</>;
    case "boost.request": {
      // Cooperative boost request (RULES.md 54.15): public table talk.
      const paid = Number(a.detail ?? 0);
      return (
        <>
          {actor} asked {target} for{" "}
          <Named kind="leader" id={a.subject ?? ""} name={getLeaderById(a.subject ?? "")?.name ?? prettifyId(a.subject ?? "")} />
          {paid > 0 ? <>, offering {paid}</> : <>, for free</>}
        </>
      );
    }
    case "reactions.quick":
      return a.subject === "on"
        ? <>Quick windows on: a reaction window ends once everyone has passed</>
        : <>Quick windows off: reaction windows last their full time</>;
    case "reactions.passed": {
      // T-0333: the settled close of a reaction pause, grouped in one entry. The label is
      // the pause's own text (the entry's subject); pass facts of another label in the same
      // commit still render as their own grouped fact line below.
      mark((f) => f.type === "reactions_passed" && (!a.subject || f.detail === a.subject));
      const group = a.facts.filter(
        (f) => f.type === "reactions_passed" && (!a.subject || f.detail === a.subject),
      );
      const ids = group
        .map((f) => f.player_id)
        .filter((pid): pid is string => !!pid);
      return reactionsPassedLine(ctx, ids, a.subject);
    }
    case "setup.faction":
      return <>{factionLabel(a.subject)} joined the table</>;
    case "setup.home":
      return <>{actor} set up their home</>;
    case "strategy.pick":
      mark((f) => f.type === "strategy_card_gained" && f.value === a.subject);
      return (
        <>
          {actor} chose {strategyCard(ctx, a.subject)}
        </>
      );
    case "strategy.play":
      return (
        <>
          {actor} played {strategyCard(ctx, a.subject)}
        </>
      );
    case "strategy.secondary": {
      // ``subject`` = inicjatywa karty (z okna secondary); starsze wpisy: brak nazwy.
      const card = a.subject ? strategyCard(ctx, a.subject) : null;
      if (a.detail?.startsWith("cannot_pay:")) {
        // T-0422 (RULES.md 30.1a): the queue reached a player who cannot pay the token.
        return (
          <>
            {actor} cannot use the secondary{card && <> of {card}</>}: no command token in the strategy pool
          </>
        );
      }
      return a.detail === "exec" ? (
        <>
          {actor} used the secondary{card && <> of {card}</>}
        </>
      ) : (
        <>
          {actor} declined the secondary{card && <> of {card}</>}
        </>
      );
    }
    case "tactical.activate": {
      // T-0274: when the entry carries the ships moved in, name them ("with 2 cruisers").
      mark((f) => f.type === "moved");
      const fleet = unitList(a.facts, ["moved"]);
      return (
        <>
          {actor} activated {sysNode}
          {fleet && <> with {fleet}</>}
        </>
      );
    }
    case "tactical.move": {
      mark((f) => f.type === "moved");
      const moved = a.facts.filter((f) => f.type === "moved");
      const total = moved.reduce((sum, f) => sum + (f.delta ?? 0), 0);
      const fleet = unitList(a.facts, ["moved"]);
      const to = moved[0]?.detail;
      return (
        <>
          {actor} moved {fleet ?? `${total} ship${total === 1 ? "" : "s"}`} from{" "}
          {sysNode}
          {to && (
            <>
              {" "}to{" "}
              <Named kind="system" id={to} name={ctx.systemName(to)} systemText={ctx.systemHint(to)} />
            </>
          )}
        </>
      );
    }
    case "tactical.produce": {
      // T-0274: what came out of the production, not just that it happened.
      mark((f) => f.type === "units");
      const produced = unitList(a.facts, ["units"]);
      return (
        <>
          {actor} produced {produced ? <>{produced} </> : "units "}in {sysNode}
        </>
      );
    }
    case "tactical.end": {
      mark((f) => f.type === "tactical_finished");
      const finished = a.facts.find((f) => f.type === "tactical_finished");
      return (
        <>
          {actor} finished the tactical action{finished && <>. {tacticalFinishedText(finished)}</>}
        </>
      );
    }
    case "tactical.capture":
      mark((f) => f.type === "planet_gained" && f.value === a.subject);
      return (
        <>
          {actor} took control of{" "}
          {a.subject ? <Named kind="planet" id={a.subject} name={resolvePlanetName(a.subject)} /> : <i>a planet</i>}
        </>
      );
    case "tactical.component": {
      mark((f) =>
        (f.type === "ability_used" ||
          f.type === "effect" ||
          f.type === "action_card" ||
          f.type === "queued_played") &&
        !!f.value &&
        !!a.subject &&
        (f.value === a.subject || f.value.split(":").pop() === a.subject),
      );
      // T-0274: name the component (from the fact that named it, or a public lookup).
      if (!a.subject || a.subject === "other") {
        return <>{actor} used a component</>;
      }
      return (
        <>
          {actor} {a.detail === "action_card" ? "played" : "used"}{" "}
          {component(a.subject, a.detail, a.via)}
        </>
      );
    }
    case "component.use": {
      mark((f) =>
        (f.type === "ability_used" ||
          f.type === "effect" ||
          f.type === "action_card" ||
          f.type === "queued_played") &&
        !!f.value &&
        !!a.subject &&
        (f.value === a.subject || f.value.split(":").pop() === a.subject),
      );
      // Leader / faction ability / breakthrough / unit as a component play (RULES.md 61.3).
      return (
        <>
          {actor} used {component(a.subject ?? "", a.detail, a.via)}
        </>
      );
    }
    case "promissory.play":
      mark((f) => f.type === "promissory_in_play" && f.value === a.subject);
      // Zagrana notka (jawna od chwili zagrania) - RULES.md 61.2.
      return (
        <>
          {actor} played note{" "}
          <Named kind="promissory" id={a.subject ?? ""} />
        </>
      );
    case "tech.exhaust": {
      mark((f) =>
        (f.type === "tech" || f.type === "tech_exhausted" || f.type === "tech_readied") &&
        f.value === a.subject,
      );
      // Host toggle: the fact names the affected player and whether it was exhausted or readied.
      const change = a.facts.find(
        (f) =>
          (f.type === "tech_exhausted" || f.type === "tech_readied") &&
          (!a.subject || f.value === a.subject),
      );
      const verb = change?.type === "tech_readied" ? "readied" : "exhausted";
      return (
        <>
          {name(ctx, change?.player_id ?? a.actor_id)} {verb}{" "}
          <Named kind="tech" id={a.subject ?? ""} name={resolveTechName(a.subject ?? "")} />
        </>
      );
    }
    case "tech.research":
      mark((f) =>
        (f.type === "tech" || f.type === "tech_exhausted" || f.type === "tech_readied") &&
        f.value === a.subject,
      );
      // T-0274: a research the label did not name reads "researched Gravity Drive".
      return (
        <>
          {actor} researched <Named kind="tech" id={a.subject ?? ""} name={resolveTechName(a.subject ?? "")} />
        </>
      );
    case "tech.gained":
      mark((f) =>
        (f.type === "tech" || f.type === "tech_exhausted" || f.type === "tech_readied") &&
        f.value === a.subject,
      );
      // T-0274 review: a technology from a relic / agenda / note is gained, never "researched".
      return (
        <>
          {actor} gained <Named kind="tech" id={a.subject ?? ""} name={resolveTechName(a.subject ?? "")} />
        </>
      );
    case "tech.ability":
      mark((f) =>
        (f.type === "tech" || f.type === "tech_exhausted" || f.type === "tech_readied") &&
        f.value === a.subject,
      );
      // A technology's own ability used outside an action (Psychoarchaeology) - the card is public.
      return (
        <>
          {actor} used <Named kind="tech" id={a.subject ?? ""} name={resolveTechName(a.subject ?? "")} />
        </>
      );
    case "leader.state": {
      mark((f) => f.type === "leader" && f.value === a.subject);
      // Host toggle: the leader fact names the affected player, not the active one.
      const change = a.facts.find(
        (f) => f.type === "leader" && (!a.subject || f.value === a.subject),
      );
      return (
        <>
          {name(ctx, change?.player_id ?? a.actor_id)} {change?.detail ?? a.detail ?? "updated"}{" "}
          <Named kind="leader" id={a.subject ?? ""} name={getLeaderById(a.subject ?? "")?.name ?? prettifyId(a.subject ?? "")} />
        </>
      );
    }
    case "combat.start":
      return (
        <>
          {battleName(a, ctx)} · {actor} attacks {a.target_id ? target : "an enemy"}
        </>
      );
    case "combat.losses":
      return (
        <>
          {battleName(a, ctx)} · {actor} took losses
        </>
      );
    case "combat.end": {
      mark((f) => f.type === "battle_result");
      const result = a.facts.find((f) => f.type === "battle_result");
      if (!a.subject) {
        // Wpis sprzed nazw bitew (bez miejsca i wyniku).
        return (
          <>
            Battle between {actor}
            {a.target_id && <> and {target}</>} ended
          </>
        );
      }
      return (
        <>
          {battleName(a, ctx)} ended ·{" "}
          {result?.detail === "winner" && result.player_id ? (
            <>{name(ctx, result.player_id)} won</>
          ) : (
            <>draw</>
          )}
        </>
      );
    }
    case "invasion.bombard":
      return (
        <>
          {actor} bombarded{" "}
          {a.subject ? <Named kind="planet" id={a.subject} name={resolvePlanetName(a.subject)} /> : detailSystem(a, ctx)}
        </>
      );
    case "invasion.defense":
      return (
        <>
          Space Cannon Defense
          {a.subject && (
            <> on <Named kind="planet" id={a.subject} name={resolvePlanetName(a.subject)} /></>
          )}{" "}
          · {actor}&apos;s landing
        </>
      );
    case "invasion.establish":
      return (
        <>
          Invasion of {detailSystem(a, ctx)} · {actor} established control
        </>
      );
    case "spacecannon.losses":
      return (
        <>
          Space Cannon fire in {detailSystem(a, ctx)} · {actor} took losses
        </>
      );
    case "combat.retreat_announce":
      return <>{actor} announced a retreat</>;
    case "combat.retreat":
      return (
        <>
          {actor} retreated
          {a.subject && <> to <Named kind="system" id={a.subject} name={ctx.systemName(a.subject)} systemText={ctx.systemHint(a.subject)} /></>}
        </>
      );
    case "invasion.declare":
      return (
        <>
          {actor} chose to start a ground combat against {target}
          {a.subject && (
            <>
              {" "}on <Named kind="planet" id={a.subject} name={resolvePlanetName(a.subject)} />
            </>
          )}
        </>
      );
    case "invasion.begin":
      return (
        <>
          {actor} began an invasion of {sysNode}
        </>
      );
    case "invasion.commit": {
      mark((f) => f.type === "landed");
      const landed = a.facts.filter((f) => f.type === "landed");
      const total = landed.reduce((sum, f) => sum + (f.delta ?? 0), 0);
      const planets = [...new Set(landed.map((f) => f.detail).filter((p): p is string => !!p))];
      return (
        <>
          {actor} landed {total > 0 ? `${total} ground force${total === 1 ? "" : "s"}` : "ground forces"}
          {planets.map((planet, i) => (
            <span key={planet}>
              {i === 0 ? " on " : ", "}
              <Named kind="planet" id={planet} name={resolvePlanetName(planet)} />
            </span>
          ))}
        </>
      );
    }
    case "spacecannon.fire":
      return <>{actor} fired Space Cannon</>;
    case "transaction":
      return (
        <>
          {actor} made a deal with {target}
        </>
      );
    case "transaction.opened":
      return (
        <>
          {actor} sat down to trade with {target}
        </>
      );
    case "transaction.agreed":
      return (
        <>
          {actor} agreed on a deal with {target}
        </>
      );
    case "transaction.closed":
      return (
        <>
          {actor} left the trading table with {target}
        </>
      );
    case "debt.give":
      return (
        <>
          {actor} gave debt tokens to {target}
        </>
      );
    // Promise cards and proposals (R47 47.9). `detail` "private" = the feed knows only the two players.
    case "promise.give":
      return <>{actor} gave {target} {a.detail === "private" ? "a private promise" : "a promise"}</>;
    case "promise.kept":
      return <>{actor}: {target} kept {a.detail === "private" ? "a private promise" : "a promise"}</>;
    case "promise.broken":
      return <>{actor}: {target} broke {a.detail === "private" ? "a private promise" : "a promise"}</>;
    case "promise.reveal":
      return <>{actor} showed the table a promise {target} broke</>;
    case "promise.settle":
      return <>{actor} settled a private deal with {target}</>;
    case "proposal.create":
      return <>{actor} proposed {a.detail === "private" ? "a private deal" : "a deal"} to {target}</>;
    case "proposal.change":
      return <>{actor} answered {target} with another {a.detail === "private" ? "private proposal" : "proposal"}</>;
    case "proposal.agree":
      return <>{actor} agreed on {a.detail === "private" ? "a private deal" : "a deal"} with {target}</>;
    case "proposal.decline":
      return <>{actor} declined {a.detail === "private" ? "a private deal" : "a deal"} with {target}</>;
    case "capture.return_own":
      return (
        <>
          {actor} returned captured {a.detail} to reinforcements
        </>
      );
    case "station.convert":
      return (
        <>
          {actor} exhausted{" "}
          {a.subject ? <Named kind="planet" id={a.subject} name={resolvePlanetName(a.subject)} /> : <i>a space station</i>}{" "}
          to convert commodities into trade goods
        </>
      );
    case "debt.return":
      return (
        <>
          {actor} returned debt tokens to {target}
        </>
      );
    case "objective.score":
      mark((f) => f.type === "objective_scored" && f.value === a.subject);
      return (
        <>
          {actor} scored{" "}
          <Named kind="objective" id={a.subject ?? ""} name={resolveObjectiveName(a.subject ?? "")} />
        </>
      );
    case "objective.reveal":
      mark((f) => f.type === "objective_revealed" && f.value === a.subject);
      return (
        <>
          {actor} revealed{" "}
          <Named kind="objective" id={a.subject ?? ""} name={resolveObjectiveName(a.subject ?? "")} />
        </>
      );
    case "agenda.reveal":
      mark((f) => f.type === "agenda" && f.value === a.subject);
      return (
        <>
          {actor} revealed <Named kind="agenda" id={a.subject ?? ""} name={resolveAgendaName(a.subject ?? "")} />
        </>
      );
    case "agenda.vote":
      return (
        <>
          {actor} cast{a.detail ? <> <b>{a.detail}</b> </> : " "}{a.detail === "1" ? "vote" : "votes"} for{" "}
          {agendaOutcomeName(ctx, a.subject)}
        </>
      );
    case "agenda.abstain":
      return <>{actor} abstained</>;
    case "agenda.cannot_vote":
      return <>{actor} could not vote</>;
    case "agenda.decide":
      return (
        <>
          {actor} chose {agendaOutcomeName(ctx, a.subject)} (tie)
        </>
      );
    case "agenda.discard":
      return <>{actor} discarded an unresolvable agenda</>;
    case "agenda.rider":
      // R_agenda_phase notes/9: only the player with 2+ successful riders chooses their order.
      return <>{actor} chose which successful rider resolves first</>;
    case "agenda.next":
      return a.subject === "COMPLETE" ? (
        <>Agendas resolved - planets readied</>
      ) : (
        <>{actor} moved on to the next agenda</>
      );
    case "scoring.finish":
      return <>Scoring finished</>;
    case "scoring.redistribute":
      return <>{actor} redistributed command tokens</>;
    case "explore.draw": {
      mark((f) => headlineSaysReveal(f, a));
      // T-0274: the drawn card is the subject, the planet (or "frontier") the detail. A pending
      // Distant Suns pair names no card yet (the choice is the player's), and older entries keep
      // the planet in the subject with no detail.
      const place =
        a.detail === "frontier" ? (
          <>a frontier token</>
        ) : a.detail ? (
          <Named kind="planet" id={a.detail} name={resolvePlanetName(a.detail)} />
        ) : null;
      if (place) {
        return (
          <>
            {actor} explored {place}
            {a.subject && (
              <>: <Named kind="explore" id={a.subject} name={exploreCardName(a.subject)} /></>
            )}
          </>
        );
      }
      return (
        <>
          {actor} explored{" "}
          <Named kind="planet" id={a.subject ?? ""} name={resolvePlanetName(a.subject ?? "")} />
        </>
      );
    }
    case "explore.resolve": {
      mark((f) => headlineSaysReveal(f, a));
      // T-0274: what the card gave, straight from the engine's resolve log. T-0926: the planet
      // comes from the reveal fact of the same card, so also several planets in one commit name
      // each planet and card.
      const revealed = subjectReveal(a);
      return (
        <>
          {actor} resolved <Named kind="explore" id={a.subject ?? ""} name={exploreCardName(a.subject)} />
          {revealed && revealPlace(revealed, ctx)}
          {a.detail && <> — {a.detail}</>}
        </>
      );
    }
    case "godmode.edit":
      return <>Manual correction (God Mode)</>;
    case "update": {
      // An entry without its own label is headed by its main fact (T-0404);
      // "State updated" remains only for an entry that carries no fact at all.
      return updateHeadline(a, ctx, factLines)?.node ?? <>State updated</>;
    }
    default: {
      const unknown: never = a.action;
      warnUnknownActivity("action", unknown);
      return prettifyId(String(unknown).replace(/[._]/g, " "));
    }
  }
}

function describeFact(
  fact: ActivityFact,
  index: number,
  a: Activity,
  ctx: ActivityContext,
): RawDescribedFact | null {
  // Show whose fact it is only when it is not the actor's own (battle summary: always — both
  // sides' losses sit side by side).
  const own = fact.player_id === a.actor_id && a.action !== "combat.end";
  const who =
    fact.player_id === null || own ? null : (
      <b>{playerName(ctx, fact.player_id)}</b>
    );
  const prefix = who ? <>{who}: </> : null;
  const key = `${fact.type}-${fact.player_id}-${fact.value ?? fact.delta}-${index}`;
  const delta = fact.delta ?? 0;
  switch (fact.type) {
    case "reactions_passed": {
      // T-0333: one grouped line per pause label. The dedicated ``reactions.passed``
      // headline already says it for its own label; a fact riding another entry (or a
      // second pause closed in the same commit) renders here - once, on its first fact.
      if (a.action === "reactions.passed" && fact.detail === a.subject) return null;
      const group = a.facts.filter(
        (f) => f.type === "reactions_passed" && f.detail === fact.detail,
      );
      const first = group.find((f) => f.player_id);
      if (!first || first !== fact) return null;
      const ids = group
        .map((f) => f.player_id)
        .filter((pid): pid is string => !!pid);
      return {
        key,
        tone: "info",
        text: reactionsPassedLine(ctx, ids, fact.detail),
      };
    }
    case "vp":
      return {
        key,
        tone: delta > 0 ? "good" : "bad",
        text: (
          <>
            {prefix}
            {delta > 0 ? "+" : ""}
            {delta} VP
          </>
        ),
      };
    case "frontier_tokens":
      // Multiverse Shift (RULES.md 62.20): one line for every frontier token placed in the entry.
      return {
        key,
        tone: "info",
        text: (
          <>
            {delta} frontier token{delta === 1 ? "" : "s"} placed in systems without planets
          </>
        ),
      };
    case "legendary_ability":
      // DS legendaries (T-0551): the named line - Echo's generic frontier_tokens line above
      // still rides along, Silence's placed-unit and Domna's moved ship are named here.
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}
            {legendaryAbilityText(fact, ctx)}
          </>
        ),
      };
    case "tarrock_result":
      // T-0552 (R60 60.7): the prediction's verdict - delta 1 drew a secret objective.
      return {
        key,
        tone: delta === 1 ? "good" : "bad",
        text: (
          <>
            {prefix}{component("planet:tarrock")} prediction {agendaOutcomeName(ctx, fact.detail)}
            {delta === 1
              ? " was correct: drew 1 secret objective"
              : " was wrong: no secret objective drawn"}
          </>
        ),
      };
    case "secondary_skipped": {
      // T-0422 (RULES.md 30.1a): a cannot-pay skip riding under another entry (the previous
      // respondent's commit). The dedicated ``strategy.secondary`` headline already says
      // the first skip, so only that one fact is suppressed there.
      const first = a.facts.find((f) => f.type === "secondary_skipped");
      if (
        first === fact &&
        a.action === "strategy.secondary" &&
        a.detail === `cannot_pay:${fact.detail ?? "no_strategy_token"}`
      ) {
        return null;
      }
      const card = fact.value ? strategyCard(ctx, fact.value) : null;
      return {
        key,
        tone: "info",
        text: (
          <>
            <b>{fact.player_id ? playerName(ctx, fact.player_id) : ""}</b> cannot use the
            secondary{card && <> of {card}</>}: no command token in the strategy pool
          </>
        ),
      };
    }
    case "tactical_finished":
      // The entry of its own says it in the headline; here it rides on another commit.
      if (a.action === "tactical.end") return null;
      return {
        key,
        tone: "info",
        text: <>{prefix}Tactical action finished. {tacticalFinishedText(fact)}</>,
      };
    case "phase_started":
      // T-0276: automatic phase advance. ``detail`` = the round when a new round began.
      return {
        key,
        tone: "info",
        text: fact.detail ? (
          <>Round {fact.detail} begins</>
        ) : (
          <>{phaseName(fact.value ?? "")} phase begins</>
        ),
      };
    case "tg":
      return {
        key,
        tone: delta > 0 ? "good" : "bad",
        text: (
          <>
            {prefix}
            {delta > 0 ? "+" : ""}
            {delta} trade good{Math.abs(delta) === 1 ? "" : "s"}
          </>
        ),
      };
    case "tech":
      if (a.action === "setup.home" && fact.value) {
        return {
          key,
          tone: "info",
          text: (
            <>
              {prefix}starts with <Named kind="tech" id={fact.value} name={resolveTechName(fact.value)} />
            </>
          ),
        };
      }
      if (
        (a.action === "tech.research" || a.action === "tech.gained") &&
        fact.value === a.subject
      ) {
        return null;
      }
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}researched <Named kind="tech" id={fact.value ?? ""} name={resolveTechName(fact.value ?? "")} />
          </>
        ),
      };
    case "ability_used": {
      // The units the ability really placed (RULES.md 64.5), in engine order - e.g. the ships
      // Sleeper Cell takes off the wrecks (T-0172). No `units` field = an old note, no list.
      const placed = Object.entries(fact.units ?? {}).filter(([, count]) => count > 0);
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}used {component(fact.value ?? "", null, fact.via)}
            {fact.detail && <>: {fact.detail}</>}
            {fact.source_position && (
              <> from {ctx.systemName(fact.source_position)}</>
            )}
            {placed.length > 0 && (
              <>
                {" "}(
                {placed.map(([base, count], i) => (
                  <span key={base}>
                    {i > 0 ? ", " : ""}
                    {count} {unitName(base, count)}
                  </span>
                ))}
                )
              </>
            )}
          </>
        ),
      };
    }
    case "offer_lapsed": {
      // T-0268: a mandatory offer that can no longer resolve was dropped instead of blocking the
      // game. One plain line: the component and the short reason from the engine.
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}{component(fact.value ?? "")} lapsed -{" "}
            {fact.detail ?? "it could no longer be resolved"}
          </>
        ),
      };
    }
    case "tech_lost":
      return {
        key,
        tone: "bad",
        text: (
          <>
            {prefix}returned <Named kind="tech" id={fact.value ?? ""} name={resolveTechName(fact.value ?? "")} /> to the deck
          </>
        ),
      };
    case "tech_exhausted":
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}exhausted <Named kind="tech" id={fact.value ?? ""} name={resolveTechName(fact.value ?? "")} />
          </>
        ),
      };
    case "tech_readied":
      return {
        key,
        tone: "good",
        text: (
          <>
            {prefix}readied <Named kind="tech" id={fact.value ?? ""} name={resolveTechName(fact.value ?? "")} />
          </>
        ),
      };
    case "strategy_card_exhausted": {
      // PAX Absol 8.23/84.1d (T-0189): a card in the common play area - no owner, so no prefix.
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}exhausted {strategyCard(ctx, fact.value)}
            {fact.detail === "trade_goods" && <> (its trade goods returned to the supply)</>}
          </>
        ),
      };
    }
    case "strategy_card_readied":
      // PAX Absol 81.6a (T-0189): the card in the common play area readied in status step 6.
      return {
        key,
        tone: "good",
        text: <>{prefix}readied {strategyCard(ctx, fact.value)}</>,
      };
    case "repaired": {
      const where =
        fact.detail === "space" ? (
          <>{fact.position ? `in ${ctx.systemName(fact.position)}` : "in space"}</>
        ) : (
          <>
            on{" "}
            <Named kind="planet" id={fact.detail ?? ""} name={resolvePlanetName(fact.detail ?? "")} />
            {fact.position ? ` (${ctx.systemName(fact.position)})` : null}
          </>
        );
      return {
        key,
        tone: "good",
        text: (
          <>
            {prefix}repaired {delta} {unitName(fact.value, delta)} {where}
          </>
        ),
      };
    }
    case "planet_gained":
      if (a.action === "tactical.capture" && fact.value === a.subject) return null;
      return {
        key,
        tone: "good",
        text: (
          <>
            {prefix}gained <Named kind="planet" id={fact.value ?? ""} name={resolvePlanetName(fact.value ?? "")} />
          </>
        ),
      };
    case "planet_lost":
      return {
        key,
        tone: "bad",
        text: (
          <>
            {prefix}lost <Named kind="planet" id={fact.value ?? ""} name={resolvePlanetName(fact.value ?? "")} />
          </>
        ),
      };
    case "planet_exhausted":
      // T-0204: a card exhausted a planet (Tactical Bombardment's assigned hits).
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}exhausted <Named kind="planet" id={fact.value ?? ""} name={resolvePlanetName(fact.value ?? "")} />
          </>
        ),
      };
    case "votes_moved":
      return {
        key,
        tone: "info",
        text: votesMovedHeadline(fact, a, ctx),
      };
    case "overrule_performed": {
      // T-0651 (PAX Overrule): one strategy card ability performed without a token (secondary)
      // or the home-system primary.
      const ability = fact.detail === "primary" ? "primary" : "secondary";
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}performed the {ability} ability of{" "}
            {strategyCard(ctx, fact.value)}
          </>
        ),
      };
    }
    case "role_declared": {
      // T-0222 (PAX Confusing Legal Text): the player is treated as the player who cast the most
      // votes for this outcome; the previous top voter ranks right after them.
      const outcome = fact.detail ? agendaOutcomeName(ctx, fact.detail) : null;
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}is treated as the player who cast the most votes
            {outcome && <> for {outcome}</>}
          </>
        ),
      };
    }
    case "action_card": {
      // The component action headline already names the card it played (T-0274).
      if (a.action === "tactical.component" && fact.value === a.subject) return null;
      const card = <Named kind="actionCard" id={fact.value ?? ""} name={resolveCardName("CARD_PLAY_ACTION_CARD", fact.value ?? "")} />;
      return {
        key,
        tone: "card",
        text: fact.player_id ? (
          <>
            {prefix}played {card}
          </>
        ) : (
          <>Action card: {card}</>
        ),
      };
    }
    case "queued_played": {
      // T-0353: a play QUEUED during a protective pause resolved in this commit - the
      // resolution is the moment it becomes public, named like a play today. ``detail``
      // is the queue kind (``action_card`` / ``promissory`` / ``component``); ``value``
      // is the card / note / ``<kind>:<component>`` id. An action card also lands on the
      // discard pile with its own ``action_card`` fact - don't say it twice.
      if (
        fact.detail === "action_card" &&
        a.facts.some((f) => f.type === "action_card" && f.value === fact.value)
      ) {
        return null;
      }
      if (fact.detail === "promissory") {
        return {
          key,
          tone: "card",
          text: (
            <>
              {prefix}played note{" "}
              <Named kind="promissory" id={fact.value ?? ""} />
            </>
          ),
        };
      }
      if (fact.detail === "component") {
        const id = (fact.value ?? "").split(":").slice(1).join(":") || fact.value || "";
        return {
          key,
          tone: "card",
          text: (
            <>
              {prefix}used {component(id, null, fact.via)}
            </>
          ),
        };
      }
      const card = <Named kind="actionCard" id={fact.value ?? ""} name={resolveCardName("CARD_PLAY_ACTION_CARD", fact.value ?? "")} />;
      return {
        key,
        tone: "card",
        text: fact.player_id ? (
          <>
            {prefix}played {card}
          </>
        ) : (
          <>Action card: {card}</>
        ),
      };
    }
    case "action_card_discarded": {
      const card = <Named kind="actionCard" id={fact.value ?? ""} name={resolveCardName("CARD_PLAY_ACTION_CARD", fact.value ?? "")} />;
      return {
        key,
        tone: "card",
        text: (
          <>
            {prefix}discarded {card}
          </>
        ),
      };
    }
    case "action_card_taken": {
      const card = <Named kind="actionCard" id={fact.value ?? ""} name={resolveCardName("CARD_PLAY_ACTION_CARD", fact.value ?? "")} />;
      return {
        key,
        tone: "card",
        text: (
          <>
            {prefix}took {card} from the discard pile
          </>
        ),
      };
    }
    case "action_card_revealed": {
      const card = <Named kind="actionCard" id={fact.value ?? ""} name={resolveCardName("CARD_PLAY_ACTION_CARD", fact.value ?? "")} />;
      return {
        key,
        tone: "card",
        text: (
          <>
            {prefix}revealed {card} from their hand
          </>
        ),
      };
    }
    case "agenda":
      return {
        key,
        tone: "card",
        text: <>Agenda: <Named kind="agenda" id={fact.value ?? ""} name={resolveAgendaName(fact.value ?? "")} /></>,
      };
    case "agenda_placement": {
      // Politics (R_politics notes/2.1): the piles are public, the cards stay face down.
      const pile = fact.value === "bottom" ? "bottom" : "top";
      const count = delta || 1;
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}placed {count} agenda card{count === 1 ? "" : "s"} on the {pile} of the deck
            (faces hidden)
          </>
        ),
      };
    }
    case "explore_card":
      // The draw's own headline already names the card (T-0274); other entries still list it.
      if (a.action === "explore.draw" && headlineSaysReveal(fact, a)) return null;
      return {
        key,
        tone: "card",
        text: (
          <>
            {prefix}revealed <Named kind="explore" id={fact.value ?? ""} name={exploreCardName(fact.value)} />
            {revealPlace(fact, ctx)}
            {fact.detail && <> ({prettifyId(fact.detail)})</>}
          </>
        ),
      };
    case "card_revealed":
      // On a draw the headline names the card; the banner still carries the reveal fact.
      if (a.action === "explore.draw" && headlineSaysReveal(fact, a)) return null;
      return {
        key,
        tone: "card",
        text: (
          <>
            {prefix}revealed{" "}
            <Named kind="explore" id={fact.value ?? ""} name={exploreCardName(fact.value)} />
            {revealPlace(fact, ctx)} — {revealOutcomeText(fact.detail)}
          </>
        ),
      };
    case "card_reveal_source": {
      if (!fact.value) return null;
      return { key, tone: "card", text: <>Revealed by {component(fact.value, null, fact.via)}</> };
    }
    case "relic_fragment":
      return {
        key,
        tone: "card",
        text: (
          <>
            {prefix}kept fragment <Named kind="explore" id={fact.value ?? ""} name={exploreCardName(fact.value)} />
          </>
        ),
      };
    case "promissory_in_play":
      // A traded note that must be played at once (Alliance / Support for the Throne,
      // R_promissory_notes notes/3.2) is described by the trade line below, chip included.
      if (a.facts.some((f) => f.type === "promissory_traded" && f.value === fact.value)) {
        return null;
      }
      return {
        key,
        tone: "card",
        text: (
          <>
            {prefix}played note{" "}
            <Named kind="promissory" id={fact.value ?? ""} />
          </>
        ),
      };
    case "promissory_traded":
      // R_promissory_notes notes/3.1: the trade itself is public; a hidden note has no id,
      // so it shows a face-down note instead of a named chip (notes/3).
      return {
        key,
        tone: "card",
        text: fact.value ? (
          <>
            {prefix}traded note{" "}
            <Named kind="promissory" id={fact.value} />
          </>
        ) : (
          <>{prefix}a promissory note changed hands (kept face down)</>
        ),
      };
    case "objective_revealed":
      return {
        key,
        tone: "card",
        text: <>Objective revealed: <Named kind="objective" id={fact.value ?? ""} name={resolveObjectiveName(fact.value ?? "")} /></>,
      };
    case "secret_scored":
      return {
        key,
        tone: "good",
        text: (
          <>
            {prefix}scored secret <Named kind="objective" id={fact.value ?? ""} name={resolveObjectiveName(fact.value ?? "")} />
          </>
        ),
      };
    case "commodities":
      return {
        key,
        tone: delta > 0 ? "good" : "bad",
        text: (
          <>
            {prefix}
            {delta > 0 ? "+" : ""}
            {delta} {Math.abs(delta) === 1 ? "commodity" : "commodities"}
          </>
        ),
      };
    case "debt":
      return { key, tone: "info", text: <>{prefix}{debtFactText(fact, ctx)}</> };
    case "promise":
      return fact.detail ? { key, tone: "info", text: <>{prefix}{promiseFactText(fact, ctx)}</> } : null;
    case "cc": {
      const pool = CC_POOL[fact.value ?? ""] ?? "command";
      return {
        key,
        tone: delta > 0 ? "good" : "info",
        text: (
          <>
            {prefix}
            {delta > 0 ? "+" : ""}
            {delta} {pool} command token{Math.abs(delta) === 1 ? "" : "s"}
          </>
        ),
      };
    }
    case "hand": {
      return {
        key,
        tone: delta > 0 ? "good" : "info",
        text: (
          <>
            {prefix}
            {delta > 0 ? "drew" : "lost"} {Math.abs(delta)} {handCards(fact.value, delta)}
          </>
        ),
      };
    }
    case "units": {
      return {
        key,
        tone: delta > 0 ? "good" : "bad",
        text: (
          <>
            {prefix}
            {delta > 0 ? "+" : ""}
            {delta} {unitName(fact.value, delta)}
          </>
        ),
      };
    }
    case "moved": {
      const to = fact.detail;
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}
            {delta} {unitName(fact.value, delta)}
            {to && (
              <>
                {" "}to{" "}
                <Named kind="system" id={to} name={ctx.systemName(to)} systemText={ctx.systemHint(to)} />
              </>
            )}
          </>
        ),
      };
    }
    case "landed":
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}
            {delta} {unitName(fact.value, delta)} landed on{" "}
            <Named kind="planet" id={fact.detail ?? ""} name={resolvePlanetName(fact.detail ?? "")} />
          </>
        ),
      };
    case "system_token":
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}placed a command token in{" "}
            <Named kind="system" id={fact.value ?? ""} name={ctx.systemName(fact.value ?? "")} systemText={ctx.systemHint(fact.value ?? "")} />
          </>
        ),
      };
    case "relic":
      {
        const lost = fact.detail === "lost";
        const placed = fact.detail === "placed";
        const purged = fact.detail === "purged";
        const exhausted = fact.detail === "exhausted";
        const ready = fact.detail === "ready";
        return {
          key,
          tone: lost || purged ? "bad" : "card",
          text: (
            <>
              {prefix}
              {placed
                ? "placed relic "
                : purged
                  ? "purged relic "
                  : lost
                    ? "lost relic "
                    : exhausted
                      ? "exhausted relic "
                      : ready
                        ? "readied relic "
                        : "gained relic "}
              <Named kind="relic" id={fact.value ?? ""} name={getRelicCopyData(fact.value ?? "", fact.copy_number)?.name} />
              {placed ? " next to the board" : null}
            </>
          ),
        };
      }
    case "frontier_card":
      return {
        key,
        tone: "card",
        text: (
          <>
            {prefix}kept <Named kind="explore" id={fact.value ?? ""} name={exploreCardName(fact.value)} />
          </>
        ),
      };
    case "leader_tg": {
      // Trade goods put on / taken off a leader card (Artuno the Betrayer, RULES.md 62.21).
      const leader = (
        <Named kind="leader" id={fact.value ?? ""} name={getLeaderById(fact.value ?? "")?.name ?? prettifyId(fact.value ?? "")} />
      );
      return {
        key,
        tone: "info",
        text:
          delta > 0 ? (
            <>
              {prefix}placed {delta} trade good{delta === 1 ? "" : "s"} on {leader}
            </>
          ) : (
            <>
              {prefix}took {-delta} trade good{delta === -1 ? "" : "s"} off {leader}
            </>
          ),
      };
    }
    case "leader": {
      if (a.action === "leader.state" && fact.value === a.subject) return null;
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}
            <Named kind="leader" id={fact.value ?? ""} name={getLeaderById(fact.value ?? "")?.name ?? prettifyId(fact.value ?? "")} />{" "}
            is now {fact.detail ?? "updated"}
          </>
        ),
      };
    }
    case "breakthrough_unlocked": {
      // Which breakthrough was gained (T-0105): the fact carries the card id. Old entries have
      // no id (or an id outside the loaded data) - keep the generic line then.
      const breakthrough = fact.value ? getBreakthroughData(fact.value) : undefined;
      if (!breakthrough) {
        return { key, tone: "good", text: <>{prefix}unlocked their breakthrough</> };
      }
      return {
        key,
        tone: "good",
        text: (
          <>
            {prefix}unlocked {component(`breakthroughs:${breakthrough.alias}`)}
          </>
        ),
      };
    }
    case "strategy_card_gained":
      if (a.action === "strategy.pick") return null;
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}took {strategyCard(ctx, fact.value)}
          </>
        ),
      };
    case "strategy_card_returned":
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}had to put back {strategyCard(ctx, fact.value)}
          </>
        ),
      };
    case "law_enacted":
      return {
        key,
        tone: "card",
        text: (
          <>
            Law in play: <Named kind="agenda" id={fact.value ?? ""} name={resolveAgendaName(fact.value ?? "")} />
            {fact.detail && <> ({agendaOutcomeName(ctx, fact.detail)})</>}
          </>
        ),
      };
    case "rider": {
      // Action-card riders and the Keleres Rider promissory note (RULES.md 62.25).
      const id = fact.value ?? "";
      const note = findPromissoryNote(id);
      return {
        key,
        tone: "card",
        text: (
          <>
            {prefix}played{" "}
            {note ? (
              <Named kind="promissory" id={id} name={note.name} />
            ) : (
              <Named kind="actionCard" id={id} name={resolveCardName("CARD_PLAY_ACTION_CARD", id)} />
            )}{" "}
            on {agendaOutcomeName(ctx, fact.detail ?? null)}
          </>
        ),
      };
    }
    case "rider_settled": {
      // R_agenda_phase notes/8-9: the rider resolved after the outcome (delta 1 = correct).
      const id = fact.value ?? "";
      const note = findPromissoryNote(id);
      return {
        key,
        tone: delta > 0 ? "good" : "bad",
        text: (
          <>
            {prefix}resolved{" "}
            {note ? (
              <Named kind="promissory" id={id} name={note.name} />
            ) : (
              <Named kind="actionCard" id={id} name={resolveCardName("CARD_PLAY_ACTION_CARD", id)} />
            )}{" "}
            - prediction on {agendaOutcomeName(ctx, fact.detail ?? null)}{" "}
            {delta > 0 ? "was correct" : "missed"}
          </>
        ),
      };
    }
    case "executive_agenda":
      // Executive Order (RULES.md 62.25): an agenda voted on now, in the action phase.
      return {
        key,
        tone: "card",
        text: (
          <>
            {prefix}put <Named kind="agenda" id={fact.value ?? ""} name={resolveAgendaName(fact.value ?? "")} /> to an
            immediate vote ({component("technologies:executiveorder")}) and acts as the speaker
          </>
        ),
      };
    case "laws_blanked":
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}used {component(fact.value ?? "", null, fact.via)}: every law is blank until the end of this turn
          </>
        ),
      };
    case "commodities_as_tg":
      return {
        key,
        tone: "good",
        text: (
          <>
            {prefix}may spend commodities as if they were trade goods for one payment (
            {component(fact.value ?? "", null, fact.via)})
          </>
        ),
      };
    case "law_repealed":
      return {
        key,
        tone: "bad",
        text: (
          <>
            Law repealed: <Named kind="agenda" id={fact.value ?? ""} name={resolveAgendaName(fact.value ?? "")} />
          </>
        ),
      };
    case "attached": {
      // Karta przy planecie: eksploracja / relikt, notka (Terraform) albo bohater (Geoform) - 62.18.
      // A PAX agenda (Ixthian Artifact) is attached to a planet the same way, so an agenda id
      // names itself instead of falling back to "an exploration card".
      const id = fact.value ?? "";
      const leader = getLeaderById(id);
      const note = leader ? undefined : findPromissoryNote(id);
      const agenda = leader || note ? undefined : getAgenda(id);
      const card = leader ? (
        <Named kind="leader" id={id} name={leader.name} />
      ) : note ? (
        <Named kind="promissory" id={id} name={note.name} />
      ) : agenda ? (
        <Named kind="agenda" id={id} name={agenda.name} />
      ) : (
        <Named kind="explore" id={id} name={exploreCardName(fact.value)} />
      );
      return {
        key,
        tone: "card",
        text: (
          <>
            {card} attached to{" "}
            <Named kind="planet" id={fact.detail ?? ""} name={resolvePlanetName(fact.detail ?? "")} />
          </>
        ),
      };
    }
    case "faction_token":
    case "faction_token_removed": {
      // Creuss wormhole tokens (RULES.md 62.19): placed / moved / returned, in a system.
      if (isCreussWormholeToken(fact.value) && fact.position) {
        const name = wormholeTokenName(fact.value);
        const pair = a.facts.find(
          (x) =>
            x.value === fact.value &&
            x.position &&
            x.type === (fact.type === "faction_token" ? "faction_token_removed" : "faction_token"),
        );
        if (fact.type === "faction_token_removed") {
          // A move is described once, by its "placed" half.
          if (pair) return null;
          return { key, tone: "bad", text: <>{name} returned to reinforcements from {systemNode(ctx, fact.position)}</> };
        }
        return {
          key,
          tone: "info",
          text: pair?.position ? (
            <>
              {prefix}moved the {name} from {systemNode(ctx, pair.position)} to {systemNode(ctx, fact.position)}
            </>
          ) : (
            <>
              {prefix}placed the {name} in {systemNode(ctx, fact.position)}
            </>
          ),
        };
      }
      // Empyrean Void Tether (RULES.md 62.20): a token on the BORDER of two systems.
      const border = tetherBorder(fact);
      if (border) {
        const between = ([p, q]: [string, string]) => (
          <>
            {systemNode(ctx, p)} and {systemNode(ctx, q)}
          </>
        );
        const other = a.facts.find(
          (x) =>
            x !== fact &&
            x.type === (fact.type === "faction_token" ? "faction_token_removed" : "faction_token") &&
            tetherBorder(x),
        );
        if (fact.type === "faction_token_removed") {
          // A move is described once, by its "placed" half.
          if (other) return null;
          return { key, tone: "bad", text: <>{component("breakthroughs:empyreanbt")} removed from the border of {between(border)}</> };
        }
        const from = other ? tetherBorder(other) : null;
        return {
          key,
          tone: "info",
          text: from ? (
            <>
              {prefix}moved the {component("breakthroughs:empyreanbt")} from the border of {between(from)} to the border of {between(border)}
            </>
          ) : (
            <>
              {prefix}placed a {component("breakthroughs:empyreanbt")} on the border of {between(border)}
            </>
          ),
        };
      }
      // Sever (Crimson Rebellion note, RULES.md 62.28): the token lies in a system.
      if (fact.value === SEVER_TOKEN && fact.position) {
        const where = fact.position;
        return {
          key,
          tone: "info",
          text:
            fact.type === "faction_token" ? (
              <>Sever token placed in {systemNode(ctx, where)}: its wormholes have no effect during movement</>
            ) : (
              <>Sever token removed from {systemNode(ctx, where)}</>
            ),
        };
      }
      // Żetony frakcji na mapie (sleeper Titans, RULES.md 61.6): detail = planeta albo "space".
      const where = fact.detail ?? "";
      const kind = prettifyId(fact.value ?? "token");
      const place =
        where && where !== "space" ? (
          <Named kind="planet" id={where} name={resolvePlanetName(where)} />
        ) : (
          <>space</>
        );
      return {
        key,
        tone: fact.type === "faction_token" ? "info" : "bad",
        text:
          fact.type === "faction_token" ? (
            <>
              {prefix}placed a {kind} token on {place}
            </>
          ) : (
            <>
              {kind} token removed from {place}
            </>
          ),
      };
    }
    case "unit_wormhole":
    case "unit_wormhole_removed": {
      // A wormhole carried by a unit (Hil Colish's delta, RULES.md 62.19) moved with it.
      if (!fact.position) return null;
      const type = fact.value ?? "";
      const name = `${type.charAt(0).toUpperCase()}${type.slice(1)} wormhole`;
      const pair = a.facts.find(
        (x) =>
          x.value === fact.value &&
          x.player_id === fact.player_id &&
          x.position &&
          x.type === (fact.type === "unit_wormhole" ? "unit_wormhole_removed" : "unit_wormhole"),
      );
      if (fact.type === "unit_wormhole_removed") {
        if (pair) return null; // a move is described once, by its "appeared" half
        return { key, tone: "bad", text: <>{name} in {systemNode(ctx, fact.position)} closed</> };
      }
      return {
        key,
        tone: "info",
        text: pair?.position ? (
          <>
            {name} moved with the ship from {systemNode(ctx, pair.position)} to {systemNode(ctx, fact.position)}
          </>
        ) : (
          <>
            {name} opened in {systemNode(ctx, fact.position)}
          </>
        ),
      };
    }
    case "objective_scored":
      if (a.action === "objective.score" && fact.value === a.subject) return null;
      return {
        key,
        tone: "good",
        text: (
          <>
            {prefix}scored <Named kind="objective" id={fact.value ?? ""} name={resolveObjectiveName(fact.value ?? "")} />
          </>
        ),
      };
    case "effect":
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}used {component(fact.value ?? "", null, fact.via)}
            {fact.detail && <> (active for {describeEffectScope(fact.detail)})</>}
          </>
        ),
      };
    case "supernova":
      return {
        key,
        tone: "bad",
        text: (
          <>
            {prefix}made {fact.position ? ctx.systemName(fact.position) : "a system"} a supernova
            for this action
          </>
        ),
      };
    case "speaker":
      if (a.action === "speaker.set") return null;
      return { key, tone: "info", text: <>{who ?? <b>{playerName(ctx, fact.player_id)}</b>} became Speaker</> };
    case "custodians_removed":
      return { key, tone: "good", text: <>The Custodians token was removed from Mecatol Rex</> };
    case "custodians_placed":
      return { key, tone: "good", text: <>The Custodians token is placed on Mecatol Rex</> };
    case "setup_placement": {
      const planet = fact.value ?? "";
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}placed {placementUnits(fact.units)} on{" "}
            <Named kind="planet" id={planet} name={resolvePlanetName(planet)} />
          </>
        ),
      };
    }
    case "deck_reshuffled":
      return { key, tone: "info", text: <>The {fact.value} discard pile was shuffled into a new deck</> };
    case "custodians_returned":
      return { key, tone: "info", text: <>The Custodians token returned to Mecatol Rex - the landing was abandoned and the influence refunded</> };
    case "eliminated": {
      // Wyeliminowany gracz znika z listy graczy - nazwa z faktu (gracz albo frakcja).
      const label =
        fact.detail || (fact.value ? prettifyId(fact.value) : playerName(ctx, fact.player_id));
      return { key, tone: "bad", text: <><b>{label}</b> was eliminated from the game</> };
    }
    case "fracture_entered":
      return {
        key,
        tone: "good",
        text: fact.player_id ? (
          <>{<b>{playerName(ctx, fact.player_id)}</b>} brought The Fracture into play</>
        ) : (
          <>The Fracture entered play</>
        ),
      };
    case "tile_replaced": {
      // Nova Seed (Muaat): kafel systemu wymieniony — detail = "<stary kafel>><nowy kafel>".
      const position = fact.value ?? "";
      const oldTile = (fact.detail ?? "").split(">")[0];
      return {
        key,
        tone: "bad",
        text: (
          <>
            <b>{oldTile ? resolveSystemName(oldTile) : position}</b> was replaced by{" "}
            <Named kind="system" id={position} name={ctx.systemName(position)} systemText={ctx.systemHint(position)} />
          </>
        ),
      };
    }
    case "ocean_card": {
      // Oceanbound (RULES.md 62.26): the ocean cards are public.
      const card = fact.value ?? "";
      const gained = fact.detail === "gained";
      return {
        key,
        tone: gained ? "good" : "bad",
        text: (
          <>
            {prefix}{gained ? "gained the ocean card " : "discarded the ocean card "}
            <Named kind="planet" id={card} name={resolvePlanetName(card)} />
          </>
        ),
      };
    }
    case "coexisting": {
      const planet = fact.value ?? "";
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}started coexisting on <Named kind="planet" id={planet} name={resolvePlanetName(planet)} />
          </>
        ),
      };
    }
    case "eanautic_dive": {
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}{component("units:deepwrought_mech")} dived from {systemNode(ctx, fact.value ?? "")} home to {systemNode(ctx, fact.detail ?? "")}
          </>
        ),
      };
    }
    case "galvanized": {
      // Galvanize (Last Bastion, RULES.md 62.27): tokens beneath units - they roll 1 more die.
      const zone = fact.detail ?? "space";
      const where = fact.position ?? "";
      return {
        key,
        tone: "good",
        text: (
          <>
            {prefix}
            {delta || 1} {unitName(fact.value, delta)} galvanized{" "}
            {zone === "space" ? (
              <>
                in <Named kind="system" id={where} name={ctx.systemName(where)} systemText={ctx.systemHint(where)} />
              </>
            ) : (
              <>
                on <Named kind="planet" id={zone} name={resolvePlanetName(zone)} />
              </>
            )}
          </>
        ),
      };
    }
    case "icon_rally": {
      // The Icon (Last Bastion breakthrough): the produced ships were placed in another system.
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}rallied the ships produced in {systemNode(ctx, fact.value ?? "")} to {systemNode(ctx, fact.detail ?? "")}
          </>
        ),
      };
    }
    case "breach_placed":
    case "breach_flipped":
    case "breach_removed": {
      // Crimson Rebellion (RULES.md 62.28): `value` = the side (after a flip: the new one).
      const where = fact.position ?? "";
      const count = delta || 1;
      const active = fact.value === "active";
      const breach = count > 1 ? "breaches" : "breach";
      return {
        key,
        tone: "info",
        text:
          fact.type === "breach_flipped" ? (
            <>
              {count} {breach} in {systemNode(ctx, where)} became {active ? "active" : "inactive"}
            </>
          ) : (
            <>
              {count} {active ? "active" : "inactive"} {breach}{" "}
              {fact.type === "breach_placed" ? "placed in" : "removed from"} {systemNode(ctx, where)}
            </>
          ),
      };
    }
    case "destruction_prevented": {
      // X-89 Bacterial Weapon PAX (T-0226): the card kept half of the owner's ground forces.
      // Metali Void Shielding PAX (T-0242): the card kept a ship in the space area (no planet).
      const count = delta || 1;
      const planet = fact.value ?? "";
      if (!planet) {
        const system = fact.position ?? "";
        return {
          key,
          tone: "good",
          text: (
            <>
              {prefix}
              {count} {count === 1 ? "ship" : "ships"} not destroyed in{" "}
              <Named kind="system" id={system} name={ctx.systemName(system)} />
            </>
          ),
        };
      }
      return {
        key,
        tone: "good",
        text: (
          <>
            {prefix}
            {count} {count === 1 ? "ground force" : "ground forces"} not destroyed on{" "}
            <Named kind="planet" id={planet} name={resolvePlanetName(planet)} />
          </>
        ),
      };
    }
    case "sundered": {
      // Sundered: units that moved or were placed into Ahk Creuxx were destroyed at once.
      const where = fact.position ?? "";
      const count = delta || 1;
      return {
        key,
        tone: "bad",
        text: (
          <>
            {prefix}
            {count} {count === 1 ? "unit" : "units"} destroyed by {component("abilities:sundered")} in{" "}
            <Named kind="system" id={where} name={ctx.systemName(where)} systemText={ctx.systemHint(where)} />
          </>
        ),
      };
    }
    case "crimson_swap": {
      // Ahk Ravin: two ships of this player traded places (a swap, not a move).
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}swapped ships between {systemNode(ctx, fact.value ?? "")} and {systemNode(ctx, fact.detail ?? "")}
          </>
        ),
      };
    }
    case "skimmed": {
      // Data Skimmer (Ral Nel, RULES.md 62.29): a discarded card went onto the breakthrough.
      const card = <Named kind="actionCard" id={fact.value ?? ""} name={resolveCardName("CARD_PLAY_ACTION_CARD", fact.value ?? "")} />;
      return {
        key,
        tone: "card",
        text: (
          <>
            {card}
            {fact.detail ? <> of {name(ctx, fact.detail)}</> : null} went onto {component("breakthroughs:ralnelbt")} of{" "}
            {name(ctx, fact.player_id ?? null)} instead of the discard pile
          </>
        ),
      };
    }
    case "survival_instinct": {
      // Survival Instinct: ships moved into the active system from an adjacent one.
      const count = delta || 1;
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}{component("abilities:survivalinstinct")}: {count} {count === 1 ? "ship" : "ships"} moved from{" "}
            {systemNode(ctx, fact.detail ?? "")} into {systemNode(ctx, fact.value ?? "")}
          </>
        ),
      };
    }
    case "structures_landed": {
      // Miniaturization (from the space area) / Nano-Link Permit (from an adjacent system).
      const count = delta || 1;
      const from = fact.detail && fact.detail !== "space" ? fact.detail : null;
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}
            {count} {count === 1 ? "structure" : "structures"} placed onto{" "}
            <Named kind="planet" id={fact.value ?? ""} name={resolvePlanetName(fact.value ?? "")} />
            {from ? (
              <>
                {" "}from{" "}
                <Named kind="system" id={from} name={ctx.systemName(from)} systemText={ctx.systemHint(from)} />
              </>
            ) : (
              " from its space area"
            )}
          </>
        ),
      };
    }
    case "last_dispatch": {
      // Last Dispatch: the retreating flagship destroyed a ship without SUSTAIN DAMAGE.
      const where = fact.position ?? "";
      return {
        key,
        tone: "bad",
        text: (
          <>
            {prefix}{component("units:ralnel_flagship")} destroyed {unitName(fact.value)}
            {fact.detail ? <> of {name(ctx, fact.detail)}</> : null} in{" "}
            <Named kind="system" id={where} name={ctx.systemName(where)} systemText={ctx.systemHint(where)} />
          </>
        ),
      };
    }
    case "plot_placed": {
      // Firmament (RULES.md 62.30): a facedown plot card with a control token (identity hidden).
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}placed facedown plot #{fact.value} with{" "}
            {fact.detail ? name(ctx, fact.detail) : "a"}&apos;s control token
          </>
        ),
      };
    }
    case "plot_token":
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}placed {name(ctx, fact.detail ?? null)}&apos;s control token on plot #{fact.value}
          </>
        ),
      };
    case "plot_secret":
      // Plots Within Plots: another player's secret scored - no victory point, a plot instead.
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}scored{fact.detail ? <> {name(ctx, fact.detail)}&apos;s</> : null} secret objective{" "}
            <Named kind="objective" id={fact.value ?? ""} name={resolveObjectiveName(fact.value ?? "")} /> with
            {component("abilities:plotsplots")} (no victory point)
          </>
        ),
      };
    case "plot_revealed":
      return {
        key,
        tone: "card",
        text: (
          <>
            {prefix}revealed plot #{delta}: <Named kind="plot" id={fact.value ?? ""} name={plotName(fact.value ?? "")} />
          </>
        ),
      };
    case "faction_flipped":
      // Puppets of the Blade -> The Blade's Orchestra: the Firmament becomes the Obsidian.
      return {
        key,
        tone: "good",
        text: (
          <>
            {prefix}became <b>{factionLabel(fact.value)}</b>
            {fact.detail ? <> (was {factionLabel(fact.detail)})</> : null} - the home system flipped
          </>
        ),
      };
    case "obsidian_fx":
      return null; // board effect only (The Blade's Orchestra / Seethe - KeyMoments)
    case "planet_destroyed": {
      // Stellar Converter / The Silver Flame: the destroyed planet token lies there now.
      const planet = fact.value ?? "";
      return {
        key,
        tone: "bad",
        text: (
          <>
            <Named kind="planet" id={planet} name={resolvePlanetName(planet)} /> was destroyed
          </>
        ),
      };
    }
    case "battle_result": {
      // Podsumowanie bitwy: zwycięzca w nagłówku, tu długość walki.
      const rounds = `${delta} round${delta === 1 ? "" : "s"}`;
      return {
        key,
        tone: fact.detail === "winner" ? "good" : "info",
        text: fact.detail === "winner" ? <>Victory after {rounds}</> : <>Draw after {rounds}</>,
      };
    }
    case "battle_retreat": {
      // T-0561: a retreat that ended the battle as a draw (Skilled Retreat) — who withdrew and where.
      const dest = fact.value ?? "";
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}withdrew
            {dest && (
              <>
                {" "}to{" "}
                <Named kind="system" id={dest} name={ctx.systemName(dest)} systemText={ctx.systemHint(dest)} />
              </>
            )}
          </>
        ),
      };
    }
    case "winner":
      return { key, tone: "good", text: <>{<b>{playerName(ctx, fact.player_id)}</b>} won the game</> };
    case "area":
    case "hero_planet":
    case "hero_ship":
      // Miejsce efektu bohatera na planszy (RULES.md 64.4; planeta Devour World - 62.24; statki
      // L1Z1X - 64.5) — tylko dla animacji, nie do feedu.
      return null;
    case "carried":
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}carried {delta} {unitName(fact.value, delta)}
          </>
        ),
      };
    case "gravity_drive": {
      const source = component(fact.detail ?? "technologies:gd");
      return {
        key,
        tone: "info",
        text: (
          <>
            {prefix}used {source} on a {unitName(fact.value)}
          </>
        ),
      };
    }
    case "cannon_shot":
      // The volley replays on the map; the feed already names the shot (`spacecannon.fire`).
      return null;
    case "rift_lost": {
      const rift = fact.detail ?? "";
      return {
        key,
        tone: "bad",
        text: (
          <>
            {prefix}lost {delta} {unitName(fact.value, delta)} to the gravity rift in{" "}
            <Named kind="system" id={rift} name={ctx.systemName(rift)} systemText={ctx.systemHint(rift)} />
          </>
        ),
      };
    }
    case "move_route": {
      // The flight itself replays on the map; the feed names only waypoints and wormhole jumps.
      const route = fact.route ?? [];
      const via = route.slice(1, -1);
      const jumped = (fact.hops ?? []).some((hop) => hop !== "lane");
      // Breaches are not wormholes (F_rebellion incursion/1).
      const breached = (fact.hops ?? []).some((hop) => hop === "breach");
      if (via.length === 0 && !jumped) return null;
      return {
        key,
        tone: "info",
        text: (
          <>
            {via.length > 0 && (
              <>
                via{" "}
                {via.map((pos, i) => (
                  <span key={`${pos}-${i}`}>
                    {i > 0 && " to "}
                    <Named kind="system" id={pos} name={ctx.systemName(pos)} systemText={ctx.systemHint(pos)} />
                  </span>
                ))}
              </>
            )}
            {jumped && <>{via.length > 0 ? ", " : ""}{breached ? "through a breach" : "through a wormhole"}</>}
          </>
        ),
      };
    }
    default: {
      const unknown: never = fact.type;
      warnUnknownActivity("fact type", unknown);
      return {
        key,
        tone: "info",
        text: prettifyId(String(fact.type)),
      };
    }
  }
}

const CC_POOL: Record<string, string> = {
  tactical_cc: "tactical",
  fleet_cc: "fleet",
  strategic_cc: "strategy",
};

const HAND_NAME: Record<string, string> = {
  action_cards: "action cards",
  promissory_notes: "promissory notes",
  secret_objectives: "secret objectives",
};

type DescribedPair = { fact: ActivityFact; index: number; described: DescribedFact };

/** One explored planet (or system): the card it drew and every fact about it. */
type Explored = { card: string | null; place: string | null; pairs: DescribedPair[] };

const isReveal = (fact: ActivityFact) => fact.type === "explore_card" || fact.type === "card_revealed";
const revealedAt = (fact: ActivityFact) => fact.planet ?? fact.position ?? null;

/**
 * T-0926: the short Activity's lines. An exploration arrives as up to three facts for one
 * card (``explore_card``, ``card_revealed``, and ``relic_fragment`` or ``attached``); one
 * explored planet is one line: planet, card, and what became of it. Two planets -> two lines,
 * also when both drew the same card. Every other fact stays its own sentence. ``facts`` (the
 * full log) keeps every fact.
 */
function shortFacts(
  a: Activity,
  ctx: ActivityContext,
  pairs: DescribedPair[],
  named: ReadonlySet<string>,
): DescribedFact[] {
  const explored: Explored[] = [];
  const exploredOf = new Map<number, Explored>();
  const join = (one: Explored, pair: DescribedPair) => {
    one.pairs.push(pair);
    exploredOf.set(pair.index, one);
  };
  const open = (card: string | null, place: string | null) => {
    const one: Explored = { card, place, pairs: [] };
    explored.push(one);
    return one;
  };
  const lacks = (one: Explored, type: ActivityFactType) => !one.pairs.some((pair) => pair.fact.type === type);

  const reveals = pairs.filter(({ fact }) => isReveal(fact) && (fact.value || revealedAt(fact)));
  for (const pair of reveals) {
    const card = pair.fact.value ?? null;
    const place = revealedAt(pair.fact);
    if (place) join(explored.find((one) => one.card === card && one.place === place) ?? open(card, place), pair);
  }
  // Before T-0926 explore_card had no planet: it belongs to the next reveal of the same card.
  for (const pair of reveals) {
    if (revealedAt(pair.fact)) continue;
    const card = pair.fact.value ?? null;
    join(explored.find((one) => one.card === card && lacks(one, pair.fact.type)) ?? open(card, null), pair);
  }
  for (const pair of pairs) {
    const { fact } = pair;
    let one: Explored | undefined;
    if (fact.type === "relic_fragment" || fact.type === "frontier_card") {
      // These carry no planet. A kept card has left its deck, so the last draw is the kept one.
      one = explored.filter((other) => other.card === fact.value && lacks(other, fact.type)).at(-1);
    } else if (fact.type === "attached") {
      const here = explored.filter((other) => fact.detail && other.place === fact.detail);
      one =
        here.find((other) => other.card === fact.value) ??
        here.at(-1) ??
        explored.find((other) => other.card === fact.value && !other.pairs.some((p) => p.fact.planet));
    }
    if (one) join(one, pair);
  }

  const done = new Set<Explored>();
  const out: DescribedFact[] = [];
  for (const pair of pairs) {
    const one = exploredOf.get(pair.index);
    if (!one) {
      out.push(pair.described);
    } else if (!done.has(one)) {
      done.add(one);
      const line = explorationLine(a, ctx, one, named);
      if (line) out.push(line);
    }
  }
  return out;
}

/** The line of one explored planet; ``null`` when the headline already says all of it. */
function explorationLine(
  a: Activity,
  ctx: ActivityContext,
  { card, pairs }: Explored,
  named: ReadonlySet<string>,
): DescribedFact | null {
  const reveals = pairs.filter((pair) => isReveal(pair.fact));
  // explore_card carries the deck (trait); an old one takes the place from its card_revealed.
  const base = reveals.find((pair) => pair.fact.type === "explore_card") ?? reveals[0];
  const placed = revealedAt(base.fact) ? base : reveals.find((pair) => revealedAt(pair.fact)) ?? base;
  const parts: ReactNode[] = [];
  // The headline may already say the card and its planet: then only the fate is news.
  const showBase = !named.has(base.described.key) || !named.has(placed.described.key);
  if (showBase) {
    const { planet, position } = placed.fact;
    const whole = placed === base ? null : describeFact({ ...base.fact, planet, position }, base.index, a, ctx);
    parts.push(whole?.text ?? base.described.text);
  }
  for (const pair of pairs) {
    const { fact, described } = pair;
    if (isReveal(fact)) continue;
    const fate = fact.value !== card
      ? null
      : fact.type === "relic_fragment" ? "kept fragment" : fact.type === "attached" ? "attached" : "kept";
    if (!fate && named.has(described.key)) continue;
    if (parts.length > 0) parts.push(fate && showBase ? " — " : " · ");
    parts.push(fate ?? described.text);
  }
  if (parts.length === 0) return null;
  return {
    key: `short:${base.described.key}`,
    type: base.fact.type,
    tone: "card",
    text: <>{parts}</>,
  };
}

export function describeActivity(
  a: Activity,
  ctx: ActivityContext,
): Described {
  const tone = KIND_TONE[a.kind] ?? KIND_TONE.misc;
  const facts: DescribedFact[] = [];
  const pairs: DescribedPair[] = [];
  const factLines: (ReactNode | null)[] = [];
  const factKeys: (string | null)[] = [];
  a.facts.forEach((fact, index) => {
    const described = describeFact(fact, index, a, ctx);
    factLines.push(described?.text ?? null);
    factKeys.push(described?.key ?? null);
    if (described) {
      const full = { ...described, type: fact.type };
      facts.push(full);
      pairs.push({ fact, index, described: full });
    }
  });
  let headline: ReactNode;
  let namedIndexes: number[];
  if (a.action === "update") {
    const picked = updateHeadline(a, ctx, factLines);
    headline = picked?.node ?? <>State updated</>;
    namedIndexes = picked?.namedIndexes ?? [];
  } else {
    const picked = headlineFor(a, ctx, factLines);
    headline = picked.node;
    namedIndexes = picked.namedIndexes;
  }
  const named = namedIndexes
    .map((index) => factKeys[index])
    .filter((key): key is string => key !== null);
  return { tone, headline, facts, named, short: shortFacts(a, ctx, pairs, new Set(named)) };
}
