import type { ReactNode } from "react";
import { Tooltip } from "@/ds";
import { agendas } from "@/entities/data/agendas";
import { promissoryNotes } from "@/entities/data/promissoryNotes";
import { lookupCardLore, lookupLoreOr } from "@/entities/lore/lookupLore";
import { getAbility } from "@/entities/lookup/abilities";
import { getActionCard } from "@/entities/lookup/actionCards";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { getExploration } from "@/entities/lookup/explorations";
import { getLeaderById } from "@/entities/lookup/leaders";
import { getPlanetData } from "@/entities/lookup/planets";
import { getPublicObjective } from "@/entities/lookup/publicObjectives";
import { getRelicData } from "@/entities/lookup/relics";
import { getSecretObjectiveData } from "@/entities/lookup/secretObjectives";
import { getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import { getTechData } from "@/entities/lookup/tech";
import { getGenericUnitDataByAsyncId, getUnitData } from "@/entities/lookup/units";
import { withVariant } from "@/entities/lookup/variantData";
import { prettifyId } from "../GameEventPanel/eventFormatting";
import { plotCardDescription } from "@/domains/setup/factionComponents";
import classes from "./Named.module.css";

export type NamedKind =
  | "actionCard"
  | "agenda"
  | "explore"
  | "tech"
  | "objective"
  | "strategy"
  | "planet"
  | "unit"
  | "leader"
  | "promissory"
  | "relic"
  | "breakthrough"
  | "ability"
  | "legendary"
  | "plot"
  | "system";

/** What the engine calls a play: its `detail`, or the prefix of a `<kind>:<id>` reference. */
const PLAY_KINDS: Record<string, NamedKind> = {
  action_card: "actionCard",
  action_cards: "actionCard",
  promissory: "promissory",
  leader: "leader",
  leaders: "leader",
  breakthrough: "breakthrough",
  breakthroughs: "breakthrough",
  ability: "ability",
  abilities: "ability",
  relic: "relic",
  relics: "relic",
  technology: "tech",
  technologies: "tech",
};

/** `leaders:<id>`, or a bare id with its kind -> the played card; null = no such kind. */
export function playRef(ref: string, kind?: string | null): { kind: NamedKind; id: string } | null {
  const [head, tail] = ref.split(":");
  const named = PLAY_KINDS[tail ? head : (kind ?? "")];
  return named ? { kind: named, id: tail || head } : null;
}

/** The name of a played card, note or component; for a bare id every kind of play is tried. */
export function playName(ref: string): string {
  const play = playRef(ref);
  const id = play?.id ?? ref.split(":").pop() ?? ref;
  for (const kind of play ? [play.kind] : new Set(Object.values(PLAY_KINDS))) {
    const name = hintFor(kind, id)?.name;
    if (name) return name;
  }
  return id;
}

export type Hint = { name: string; meta?: string; lines: string[]; lore?: string };

/** A plot card's name from its alias ("seethe" -> "Seethe"). */
export function plotName(alias: string): string {
  return alias ? alias.charAt(0).toUpperCase() + alias.slice(1) : alias;
}

const agendaByAlias = new Map(agendas.map((a) => [a.alias, a]));
const promissoryByAlias = new Map(promissoryNotes.map((n) => [n.alias, n]));
/** With the text of the variant in play, as in `getPromissoryNoteData`. */
const noteByAlias = (alias: string) => withVariant("promissory_notes", alias, promissoryByAlias.get(alias));

/**
 * A promissory note by its id: a faction note, or a generic one held as `<colour>_sftt`
 * (`absol_<colour>_ps`), whose data is one template for every colour.
 */
function findNote(id: string): { name: string; text: string } | undefined {
  const exact = noteByAlias(id);
  if (exact) return exact;
  const parts = id.split("_");
  for (const [i, color] of parts.entries()) {
    const alias = parts.map((part, j) => (j === i ? "<color>" : part)).join("_");
    const template = noteByAlias(alias);
    if (template) {
      return { name: template.name, text: template.text.replaceAll("<color>", prettifyId(color)) };
    }
  }
  return undefined;
}

function clean(lines: (string | undefined | null)[]): string[] {
  return lines.map((l) => l?.trim() ?? "").filter((l) => l.length > 0);
}

/** Dokłada przygaszone lore karty (pole z `cardLore.ts`), jeśli jest wpisane. */
function withLore(hint: Hint | null, ...sources: [Parameters<typeof lookupCardLore>[0], string][]): Hint | null {
  if (!hint) return hint;
  for (const [kind, id] of sources) {
    const lore = lookupCardLore(kind, id);
    if (lore) return { ...hint, lore };
  }
  return hint;
}

/** Lore for cards whose starting text comes from game data (see `lookupLoreOr`). */
function withLoreOr(
  hint: Hint | null,
  kind: Parameters<typeof lookupLoreOr>[0],
  id: string,
  fallback?: string,
): Hint | null {
  const lore = hint ? lookupLoreOr(kind, id, fallback) : undefined;
  return hint && lore ? { ...hint, lore } : hint;
}

export function hintFor(
  kind: NamedKind,
  id: string,
  extra?: { idMap?: Record<number, string>; systemText?: string },
): Hint | null {
  const hint = baseHint(kind, id, extra);
  switch (kind) {
    case "actionCard":
      return withLoreOr(hint, "actionCard", id, getActionCard(id)?.flavorText);
    case "relic":
      return withLoreOr(hint, "relic", id, getRelicData(id)?.flavourText);
    case "explore":
      return withLoreOr(hint, "exploration", id, getExploration(id)?.flavorText);
    case "planet":
      return withLoreOr(hint, "planet", id, getPlanetData(id)?.flavourText ?? undefined);
    case "agenda":
      return withLore(hint, ["agenda", id]);
    case "tech":
      return withLore(hint, ["technology", id]);
    case "objective":
      return withLore(hint, ["publicObjective", id], ["secretObjective", id]);
    case "leader":
      return withLore(hint, ["leader", id]);
    case "promissory":
      return withLore(hint, ["promissoryNote", id]);
    case "breakthrough":
      return withLore(hint, ["breakthrough", id]);
    case "ability":
      return withLore(hint, ["ability", id]);
    case "plot":
      return withLore(hint, ["plot", id]);
    default:
      return hint;
  }
}

function baseHint(
  kind: NamedKind,
  id: string,
  extra?: { idMap?: Record<number, string>; systemText?: string },
): Hint | null {
  switch (kind) {
    case "actionCard": {
      const c = getActionCard(id);
      if (!c) return null;
      return {
        name: c.name,
        meta: c.window ? `Action card · ${c.window}` : "Action card",
        lines: clean([c.text]),
      };
    }
    case "agenda": {
      const a = agendaByAlias.get(id);
      if (!a) return null;
      return {
        name: a.name,
        meta: `Agenda · ${a.type}`,
        lines: clean([a.target, a.text1, a.text2]),
      };
    }
    case "explore": {
      const e = getExploration(id);
      if (!e) return null;
      return {
        name: e.name,
        meta: e.type ? `Exploration · ${prettifyId(e.type)}` : "Exploration",
        lines: clean([e.text]),
      };
    }
    case "tech": {
      const t = getTechData(id);
      if (!t) return null;
      return {
        name: t.name,
        meta: clean([
          "Technology",
          t.types?.[0] ? prettifyId(t.types[0].toLowerCase()) : null,
          t.requirements ? `Prerequisites: ${t.requirements}` : null,
        ]).join(" · "),
        lines: clean([t.text]),
      };
    }
    case "objective": {
      const o = getPublicObjective(id) ?? getSecretObjectiveData(id);
      if (!o) return null;
      return {
        name: o.name,
        meta: `Objective · ${o.points} VP · ${o.phase}`,
        lines: clean([o.text]),
      };
    }
    case "strategy": {
      const card = getStrategyCardByInitiative(Number(id), extra?.idMap);
      if (!card) return null;
      return {
        name: card.name,
        meta: `Strategy card · initiative ${card.initiative}`,
        lines: clean([
          ...card.primaryTexts.map((t) => `Primary: ${t}`),
          ...card.secondaryTexts.map((t) => `Secondary: ${t}`),
        ]),
      };
    }
    case "planet": {
      const p = getPlanetData(id);
      if (!p) return null;
      const traits = (p.planetTypes ?? (p.planetType ? [p.planetType] : [])).join(", ");
      return {
        name: p.name,
        meta: `Planet · ${p.resources} resources / ${p.influence} influence`,
        lines: clean([
          traits ? `Type: ${prettifyId(traits.toLowerCase())}` : null,
          p.techSpecialties?.length
            ? `Tech specialty: ${p.techSpecialties.join(", ")}`
            : null,
          p.legendaryAbilityName
            ? `${p.legendaryAbilityName}: ${p.legendaryAbilityText ?? ""}`
            : null,
        ]),
      };
    }
    case "unit": {
      const u = getUnitData(id) ?? getGenericUnitDataByAsyncId(id);
      if (!u) return null;
      const dice =
        u.combatDieCount && u.combatDieCount > 1 ? ` (${u.combatDieCount} dice)` : "";
      return {
        name: u.name,
        meta: clean(["Unit", u.subtitle]).join(" · "),
        lines: clean([
          u.cost != null ? `Cost: ${u.cost}` : null,
          u.combatHitsOn != null ? `Combat: ${u.combatHitsOn}+${dice}` : null,
          u.moveValue != null ? `Move: ${u.moveValue}` : null,
          u.capacityValue != null ? `Capacity: ${u.capacityValue}` : null,
          u.ability,
        ]),
      };
    }
    case "leader": {
      const l = getLeaderById(id);
      if (!l) return null;
      return {
        name: l.name,
        meta: `${prettifyId(l.type.toLowerCase())}${l.title ? ` · ${l.title}` : ""}`,
        lines: clean([
          l.abilityWindow ? `${l.abilityWindow}:` : null,
          l.abilityText,
          l.unlockCondition ? `Unlock: ${l.unlockCondition}` : null,
        ]),
      };
    }
    case "promissory": {
      const n = findNote(id);
      if (!n) return null;
      return { name: n.name, meta: "Promissory note", lines: clean([n.text]) };
    }
    case "relic": {
      const r = getRelicData(id);
      if (!r) return null;
      return { name: r.name, meta: r.isFakeRelic ? "Frontier card" : "Relic", lines: clean([r.text]) };
    }
    case "breakthrough": {
      const b = getBreakthroughData(id);
      if (!b) return null;
      return {
        // The display name is broken into lines for the card.
        name: (b.displayName || b.name).replace(/\s+/g, " "),
        meta: b.synergy?.length
          ? `Breakthrough · synergy ${b.synergy.map((s) => prettifyId(s.toLowerCase())).join(" / ")}`
          : "Breakthrough",
        lines: clean([b.text]),
      };
    }
    case "ability": {
      const a = getAbility(id);
      if (!a) return null;
      return {
        name: a.name,
        meta: "Faction ability",
        lines: clean([
          a.permanentEffect,
          a.window ? `${a.window}:` : null,
          a.windowEffect,
        ]),
      };
    }
    case "plot": {
      // Firmament / Obsidian plot card (RULES.md 62.30): official text (``genericcards``).
      const text = plotCardDescription(id, false);
      if (!text) return null;
      return { name: plotName(id), meta: "Plot card", lines: clean(text.split("\n")) };
    }
    case "legendary": {
      const p = getPlanetData(id);
      if (!p?.legendaryAbilityName) return null;
      return {
        name: p.legendaryAbilityName,
        meta: `Planet ability · ${p.name}`,
        lines: clean([p.legendaryAbilityText]),
      };
    }
    case "system":
      return extra?.systemText
        ? { name: "", lines: clean([extra.systemText]) }
        : null;
  }
}

export function HintBody({ hint }: { hint: Hint }) {
  return (
    <div className={classes.hint}>
      {hint.name && <b className={classes.title}>{hint.name}</b>}
      {hint.meta && <small className={classes.meta}>{hint.meta}</small>}
      {hint.lines.map((line, index) => (
        <p key={index} className={classes.line}>
          {line}
        </p>
      ))}
      {hint.lore && <p className={classes.lore}>{hint.lore}</p>}
    </div>
  );
}

/**
 * A name from the game (card, tech, planet, objective…) that explains itself on
 * hover: type, cost/window and the rules text, read from the bundled data.
 * Falls back to the plain name when nothing is known about the id.
 * With `via` (Ssruu copying another agent) it reads "Ssruu (as Captain Mendosa)" and shows
 * both descriptions.
 */
export function Named({
  kind,
  id,
  name,
  idMap,
  systemText,
  via,
  children,
}: {
  kind: NamedKind;
  id: string;
  /** Display name; defaults to the one in the data. */
  name?: string;
  idMap?: Record<number, string>;
  systemText?: string;
  /** Leader id of the card really used when this component's text was only borrowed. */
  via?: string | null;
  children?: ReactNode;
}) {
  const hint = hintFor(kind, id, { idMap, systemText });
  const lender = via ? hintFor("leader", via) : null;
  const own = children ?? name ?? hint?.name ?? prettifyId(id);
  const label = lender ? <>{lender.name} (as {own})</> : own;
  if (!hint && !lender) return <i className={classes.unknown}>{label}</i>;
  return (
    <Tooltip
      label={
        <>
          {lender && <HintBody hint={lender} />}
          {hint && <HintBody hint={hint} />}
        </>
      }
      multiline
      withArrow
      openDelay={200}
      maw={320}
      events={{ hover: true, focus: true, touch: true }}
    >
      <i className={classes.named} tabIndex={0}>
        {label}
      </i>
    </Tooltip>
  );
}
