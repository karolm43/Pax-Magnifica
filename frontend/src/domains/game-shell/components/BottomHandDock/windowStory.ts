import { useEffect, useMemo, useRef } from "react";
import { useGameData } from "@/state/useGameContext";
import { useAppStore } from "@/state/appStore";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { getAgenda } from "@/entities/lookup/agendas";
import { getActionCard } from "@/entities/lookup/actionCards";
import { getTechData } from "@/entities/lookup/tech";
import { getUnitData } from "@/entities/lookup/units";
import { useActivityContext } from "../ActivityPanel/useActivityContext";
import type { WindowFactsData, WindowResultData } from "@/entities/data/types";

/**
 * Facts to sentences for reaction windows (T-0886): who did what and where,
 * what follows a pass, and how the window ended. Pure functions over the
 * backend's public `WindowFactsData` (`core/reaction_pause.window_facts`) -
 * no hand data ever reaches them. Display names come from caller-supplied
 * resolvers (player/system/unit/component lookups); without one, the raw
 * id is shown. The STORIES and PASS_LINES tables below are the guard: a
 * test on both sides fails when a new pause point has no entry in them.
 */

/** Display-name resolvers for the raw ids in the facts. All optional. */
export type WindowStoryResolvers = {
  player?: (id: string) => string;
  system?: (position: string) => string;
  unit?: (baseType: string) => string;
  component?: (id: string) => string;
};

/**
 * The one resolver set for both reaction banners (T-0886 attempt 2): the same
 * lookups the Activity feed uses. Nothing here reads a hand.
 */
export function useWindowStoryResolvers(): WindowStoryResolvers {
  const gameData = useGameData();
  const activityCtx = useActivityContext(undefined);
  return useMemo(
    () => ({
      player: (id: string) => {
        const p = gameData?.playerData?.find((x) => x.discordId === id);
        return (p ? getPlayerFactionDisplayName(p)?.trim() : "") || p?.displayName || id;
      },
      system: activityCtx.systemName,
      unit: (base: string) => getUnitData(base)?.name ?? base,
      component: (id: string) =>
        getAgenda(id)?.name ?? getActionCard(id)?.name ?? getTechData(id)?.name ?? id,
    }),
    [gameData?.playerData, activityCtx.systemName],
  );
}

/**
 * The "how it ended" notice (T-0886 attempt 2), shared by both banners:
 * fires once when a NEW result of this banner's kind lands. A result that
 * already existed at mount is recorded silently (a reload must not fire
 * it), while a first result after mounting with none DOES fire. After an
 * Undo/Hold rewind the seq goes backwards (or the result vanishes): a lower
 * seq or null resets the guard silently - only a higher seq fires. The
 * `undefined` sentinel separates "never observed" from "observed null", and
 * the seq guard makes StrictMode's double effect harmless.
 */
export function useWindowCloseNotice(
  result: WindowResultData | null | undefined,
  kind: "pause" | "sabotage",
  resolvers: WindowStoryResolvers,
): void {
  const setNotice = useAppStore((s) => s.setNotice);
  const seenSeq = useRef<number | null | undefined>(undefined);
  useEffect(() => {
    if (!result) {
      seenSeq.current = null; // observed "no result": the next result is a fresh close
      return;
    }
    const prev = seenSeq.current;
    seenSeq.current = result.seq;
    if (prev === undefined) return; // first sight at mount: record only
    const fresh = prev === null || result.seq > prev;
    if (fresh && result.kind === kind) {
      // ~4 s and click-through (PhaseNoticePanel reads ttlMs): only this
      // notice gets the short timer, other info notices keep the default.
      setNotice(windowResultNotice(result, resolvers), "info", 4000);
    }
  }, [result, kind, setNotice, resolvers]);
}

type F = WindowFactsData | null | undefined;

const player = (r: WindowStoryResolvers, id: string | null | undefined) =>
  id ? (r.player?.(id) ?? id) : "";
const who = (r: WindowStoryResolvers, f: F) => player(r, f?.actor) || "A player";
const where = (r: WindowStoryResolvers, f: F) => {
  const system = f?.system ? (r.system?.(f.system) ?? f.system) : "";
  if (f?.planet) {
    // A planet whose name equals its system's (Mecatol Rex) is said once.
    return system && f.planet !== system ? `${f.planet} in ${system}` : f.planet;
  }
  return system;
};
const vs = (r: WindowStoryResolvers, f: F) => {
  const a = player(r, f?.attacker);
  const d = player(r, f?.defender);
  return a && d ? `${a} against ${d}` : a || d;
};
const unitName = (r: WindowStoryResolvers, f: F) =>
  f?.units?.[0] ? (r.unit?.(f.units[0]) ?? f.units[0]) : "";
const article = (name: string) => (/^[aeiou]/i.test(name) ? "an" : "a");
const component = (r: WindowStoryResolvers, f: F) =>
  f?.card ? (r.component?.(f.card) ?? f.card) : "";

function combatStory(r: WindowStoryResolvers, f: F, lead: string): string {
  const place = where(r, f);
  const sides = vs(r, f);
  const parts = [lead, sides && `(${sides})`, place && `in ${place}`].filter(Boolean);
  return `${parts.join(" ")}.`;
}

const STORIES: Record<string, (r: WindowStoryResolvers, f: F) => string> = {
  "strategy.action/when": (r, f) => `${who(r, f)} announced a strategy card.`,
  "agenda.revealed/after": (r, f) => {
    const agenda = component(r, f);
    return `${who(r, f)} revealed ${agenda || "an agenda"}.`;
  },
  "combat.won/after": (r, f) => combatStory(r, f, "Combat ended"),
  "combat/start": (r, f) => combatStory(r, f, "Combat starts"),
  "combat.round/start": (r, f) => combatStory(r, f, "A new combat round starts"),
  "combat.roll/before": (r, f) =>
    combatStory(r, f, f?.kind === "afb" ? "Before the Anti-Fighter Barrage roll" : "Before the combat roll"),
  "combat.round/end": (r, f) => combatStory(r, f, "The combat round ends"),
  "combat/end": (r, f) => combatStory(r, f, "Combat ended"),
  "combat.step/start": (r, f) => combatStory(r, f, "Space Cannon Offense"),
  "combat.roll/after": (r, f) => {
    const place = where(r, f);
    const sides = [f?.attacker, f?.defender]
      .map((id) => {
        const name = player(r, id);
        const hits = id ? f?.hitsBy?.[id] : undefined;
        if (!name) return "";
        return hits === undefined
          ? name
          : `${name}: ${hits} ${hits === 1 ? "hit" : "hits"} to assign`;
      })
      .filter(Boolean)
      .join(", ");
    return `After the combat roll${place ? ` in ${place}` : ""}${sides ? ` - ${sides}` : ""}.`;
  },
  "combat.step/after": (r, f) => STORIES["combat.roll/after"](r, f),
  "unit.sustain_damage/after": (r, f) => {
    const unit = unitName(r, f);
    const place = where(r, f);
    const left = f?.hitsLeft ?? f?.hits;
    return (
      `${who(r, f)} sustained damage on ` +
      `${unit ? `${article(unit)} ${unit}` : "a ship"}` +
      `${place ? ` in ${place}` : ""}` +
      `${left ? `: ${left} ${left === 1 ? "hit" : "hits"} left to assign` : ""}.`
    );
  },
  "phase/end": (_r, f) =>
    f?.kind === "strategy" ? "The strategy phase is ending." : "The phase is ending.",
  "phase/start": (_r, f) =>
    f?.kind ? `The ${f.kind} phase is starting.` : "A phase is starting.",
  "economy.commodities_replenished/when": (r, f) =>
    `${who(r, f)} replenished commodities.`,
  "strategy.cards_returned/when": () => "Strategy cards are about to be returned.",
  "unit.ability_used/when": (r, f) => {
    const place = where(r, f);
    const whoName = player(r, f?.actor);
    return `Before ${whoName ? `${whoName}'s` : "a"} unit ability roll${place ? ` in ${place}` : ""}.`;
  },
  "unit.ability_used/after": (r, f) => {
    const place = where(r, f);
    const whoName = player(r, f?.actor);
    return `After ${whoName ? `${whoName}'s` : "a"} unit ability roll${place ? ` in ${place}` : ""}.`;
  },
  "invasion/start": (r, f) => {
    const place = where(r, f);
    const sides = vs(r, f);
    return `Invasion${sides ? ` - ${sides}` : ""}${place ? ` in ${place}` : ""}.`;
  },
  "tactical.units_committed/after": (r, f) => {
    const place = where(r, f);
    // "on" a planet, "in" a system (several planets landed on names only the system).
    const prep = f?.planet ? "on" : "in";
    return `${who(r, f)} committed units${place ? ` ${prep} ${place}` : ""}.`;
  },
  "agenda.votes_cast/when": (r, f) => {
    const agenda = component(r, f);
    return `${who(r, f)} is about to cast votes${agenda ? ` on ${agenda}` : ""}.`;
  },
  "agenda.votes_cast/after": (r, f) => {
    const agenda = component(r, f);
    return `${who(r, f)} cast votes${agenda ? ` on ${agenda}` : ""}.`;
  },
  "turn/start": (r, f) => `${who(r, f)}'s turn is starting.`,
  "technology.research/after": (r, f) => {
    const tech = component(r, f);
    return `${who(r, f)} researched ${tech || "a technology"}.`;
  },
  "tactical.ships_moved/after": (r, f) => {
    const place = where(r, f);
    return `${who(r, f)} moved ships${place ? ` into ${place}` : ""}.`;
  },
  "planet.control_gained/after": (r, f) => {
    const planet = f?.planet ?? "";
    return `${who(r, f)} gained control of ${planet || "a planet"}.`;
  },
  "tactical.action/end": (r, f) => {
    const place = where(r, f);
    return `${who(r, f)}'s tactical action${place ? ` in ${place}` : ""} ended.`;
  },
  "combat.hits_assigned/before": (r, f) => {
    const place = where(r, f);
    const hits = f?.hits ?? (f?.actor ? f?.hitsBy?.[f.actor] : undefined);
    if (hits === undefined) {
      return `${who(r, f)} assigns hits${place ? ` in ${place}` : ""}.`;
    }
    return (
      `${who(r, f)} has ${hits} ` +
      `${hits === 1 ? "hit" : "hits"} to assign${place ? ` in ${place}` : ""}.`
    );
  },
  // Who played which card and everything they had to announce before
  // Sabotage (T-0901): target players, planets and cards, systems, counted
  // units, a variable-cost amount, and every other announced choice with its
  // meaning (a predicted outcome, a strategy card, a trait, a technology, a
  // fragment, dice to reroll, token pools, an announced number). The singular
  // fields are the fallback for facts built before the lists.
  "sabotage": (r, f) => {
    const targets = [
      ...(f?.players ?? []).map((id) => player(r, id)),
      ...(f?.players?.length ? [] : f?.target ? [player(r, f.target)] : []),
    ].filter(Boolean);
    const planets = [
      ...(f?.planets ?? []),
      ...(f?.planets?.length ? [] : f?.planet ? [f.planet] : []),
    ];
    const systems = [
      ...(f?.systems ?? []).map((pos) => r.system?.(pos) ?? pos),
      ...(f?.systems?.length ? [] : f?.system ? [r.system?.(f.system) ?? f.system] : []),
    ].filter((name) => !planets.includes(name)); // a planet named like its system is said once
    const cards = (f?.cards ?? []).map((id) => r.component?.(id) ?? id);
    const units = countedUnits(r, f?.units ?? []);
    const onList = [...targets, ...planets, ...cards];
    const announcedParts = (f?.announced ?? []).map((choice) => {
      if (choice.kind === "outcome") return `predicting ${choice.text}`;
      if (choice.kind === "dice") return choice.text;
      return `(${choice.text})`;
    });
    const parts = [
      `${who(r, f)} played ${component(r, f) || "a card"}`,
      onList.length ? `on ${joinNames(onList)}` : "",
      systems.length ? `in ${joinNames(systems)}` : "",
      units.length ? `with ${joinNames(units)}` : "",
      f?.amount ? `paying ${f.amount}` : "",
      ...announcedParts,
    ].filter(Boolean);
    return `${parts.join(" ")}.`;
  },
};

/** "Who did what and where" for a window kind; falls back to facts + label. */
export function windowStory(
  kind: string,
  facts: F,
  label: string | null | undefined,
  resolvers: WindowStoryResolvers = {},
): string {
  const story = STORIES[kind]?.(resolvers, facts);
  if (story) return story;
  const whoName = player(resolvers, facts?.actor);
  const place = where(resolvers, facts);
  const head = label?.trim() ?? "";
  const parts = [whoName, head && `${head.charAt(0).toLowerCase()}${head.slice(1)}`, place && `in ${place}`]
    .filter(Boolean)
    .join(" ");
  return parts ? `${parts.charAt(0).toUpperCase()}${parts.slice(1)}.` : "A reaction window is open.";
}

const PASS_LINES: Record<string, string> = {
  "strategy.action/when": "If you pass: the strategy card play continues.",
  "agenda.revealed/after": "If you pass: voting starts with the revealed agenda.",
  "combat.won/after": "If you pass: the combat ends and its result stands.",
  "unit.sustain_damage/after": "If you pass: hit assignment continues.",
  "phase/end": "If you pass: the phase ends.",
  "economy.commodities_replenished/when": "If you pass: the commodities stay replenished.",
  "phase/start": "If you pass: the phase starts.",
  "strategy.cards_returned/when": "If you pass: the strategy cards are returned and the round ends.",
  "combat/start": "If you pass: the combat begins.",
  "combat.round/start": "If you pass: the combat round goes on.",
  "combat.roll/before": "If you pass: the combat roll happens.",
  "unit.ability_used/when": "If you pass: the roll happens as it stands.",
  "combat.roll/after": "If you pass: hit assignment continues.",
  "combat.step/after": "If you pass: hit assignment continues.",
  "unit.ability_used/after": "If you pass: the roll stands.",
  "combat.round/end": "If you pass: the combat round ends.",
  "combat/end": "If you pass: the combat ends.",
  "invasion/start": "If you pass: the invasion proceeds.",
  "combat.step/start": "If you pass: Space Cannon Offense proceeds.",
  "tactical.units_committed/after": "If you pass: the invasion proceeds.",
  "agenda.votes_cast/when": "If you pass: the vote is cast without your card.",
  "agenda.votes_cast/after": "If you pass: the voting continues.",
  "turn/start": "If you pass: the turn begins.",
  "technology.research/after": "If you pass: the research stands.",
  "tactical.ships_moved/after": "If you pass: the tactical action continues.",
  "planet.control_gained/after": "If you pass: control of the planet stands.",
  "tactical.action/end": "If you pass: the tactical action ends.",
  "combat.hits_assigned/before": "If you pass: the hits are assigned next.",
  "sabotage": "If you pass: the card resolves unless somebody cancels it.",
};

const DEFAULT_PASS_LINE = "If you pass: the game continues without your reaction.";

/**
 * The "what follows a pass" line for a window kind. `counter` is the Sabotage
 * counter-window (a Sabotage itself waiting on Instinct Training, RULES.md
 * 62.9): there a pass lets the Sabotage cancel the waiting card. `facts` name
 * the roll the same way the story does (Anti-Fighter Barrage or combat).
 */
export function windowPassLine(kind: string, counter = false, facts?: F): string {
  if (kind === "sabotage" && counter) {
    return "If you pass: Sabotage cancels the card unless somebody cancels the Sabotage.";
  }
  if (kind === "combat.roll/before" && facts?.kind === "afb") {
    return "If you pass: the Anti-Fighter Barrage roll happens.";
  }
  return PASS_LINES[kind] ?? DEFAULT_PASS_LINE;
}

/** The real story/pass tables (the guard test compares their keys). */
export const WINDOW_STORIES = STORIES;
export const WINDOW_PASS_LINES = PASS_LINES;

/** Units with their count: two cruisers are said as "2 Cruisers", one as "Cruiser". */
function countedUnits(r: WindowStoryResolvers, units: string[]): string[] {
  const counts = new Map<string, number>();
  for (const base of units) counts.set(base, (counts.get(base) ?? 0) + 1);
  return [...counts].map(([base, count]) => {
    const name = r.unit?.(base) ?? base;
    if (count === 1) return name;
    const lower = name.toLowerCase();
    const plural = lower === "infantry" || lower === "pds" || name.endsWith("s") ? name : `${name}s`;
    return `${count} ${plural}`;
  });
}

function joinNames(names: string[]): string {
  if (names.length <= 1) return names[0] ?? "";
  return `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}

/** The "how it ended" notice text for a closed window's public result. */
export function windowResultNotice(
  result: WindowResultData,
  resolvers: WindowStoryResolvers = {},
): string {
  if (result.kind === "sabotage") {
    const card = result.cardId ? (resolvers.component?.(result.cardId) ?? result.cardId) : "The card";
    const canceller = result.playedBy[0] ? player(resolvers, result.playedBy[0]) : "";
    if (result.cancelled) {
      return canceller ? `${canceller} cancelled ${card}.` : `${card} was cancelled.`;
    }
    return `${card} resolved.`;
  }
  const names = result.playedBy.map((id) => player(resolvers, id)).filter(Boolean);
  if (names.length > 0) {
    return `${joinNames(names)} made a play in the reaction window.`;
  }
  const label = result.label?.trim();
  return label ? `Nobody reacted (${label}).` : "Nobody reacted in the reaction window.";
}
