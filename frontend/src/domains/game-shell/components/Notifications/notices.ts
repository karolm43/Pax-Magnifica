import type { ReactNode } from "react";
import type { ActivityEntry, ActivityFact } from "@/api/useBoardEditor";
import type { TableRoll, WindowResultData } from "@/entities/data/types";
import { getActionCard } from "@/entities/lookup/actionCards";
import { describeActivity, playerName, type ActivityContext } from "../ActivityPanel/describeActivity";
import { hintFor, playRef, type NamedKind } from "../ActivityPanel/Named";
import { windowResultNotice, type WindowStoryResolvers } from "../BottomHandDock/windowStory";

/*
 * What the one notice at the top says (`docs/plans/notices-and-decisions.md` section 1) and in which
 * order. Pure: the hook (`useNotices.ts`) feeds it and keeps the time. The sentences come from the
 * Activity feed (`describeActivity`) and the reaction windows (`windowStory`).
 */

export type NoticeCard = { kind: NamedKind; id: string };

export type Notice = {
  id: string;
  /** `event` = something at the table; `error` / `info` = an answer to this viewer only. */
  kind: "event" | "error" | "info";
  parts: ReactNode[];
  /** The cards it names: a small picture, and their text on hover. */
  cards: NoticeCard[];
  /** Notices left out before this one ("+N in Activity"). */
  more: number;
};

/** A notice is readable for at least this long, however many wait behind it. */
export const NOTICE_MIN_MS = 2000;
/** How long a notice stays when nothing waits. */
export const NOTICE_MS = 5000;
/** With more than this many waiting only the newest is shown. */
export const NOTICE_MAX_WAITING = 3;
/** While a scene or the dice hold the news back, only this many of the newest are kept. */
export const NEWS_KEPT = 12;

/* ---------------------------------------------------------------- what counts as news ---- */

/** Leaders, breakthroughs and action cards: the plays the table hears about (spec 1.6). */
const TABLE_PLAYS: ReadonlySet<NamedKind> = new Set(["leader", "breakthrough", "actionCard"]);

function playedCard(ref: string | null | undefined, kind?: string | null): NoticeCard | null {
  const play = playRef(ref ?? "", kind);
  return play && TABLE_PLAYS.has(play.kind) ? play : null;
}

/**
 * The card of a fact the table should hear about; null = the fact is only in Activity.
 * Every fact type this switch turns into a card is one of the news facts in ``activityNews.ts``
 * (a subset, pinned by ``notices.test.ts``); the notice keeps its own rules on top.
 */
function factCard(f: ActivityFact, a: ActivityEntry["activity"], own: ReadonlySet<string>): NoticeCard | null {
  if (!f.value) return null;
  // A face-up card is news for everybody, also for the player who drew it.
  if (f.type === "card_revealed") return { kind: getActionCard(f.value) ? "actionCard" : "explore", id: f.value };
  // An effect names the player it helps, so there the actor of the entry decides whose move it was.
  if (own.has((f.type === "effect" ? a.actor_id : f.player_id) ?? "")) return null;
  switch (f.type) {
    case "action_card":
      return { kind: "actionCard", id: f.value };
    case "breakthrough_unlocked":
      return { kind: "breakthrough", id: f.value };
    case "ability_used":
    case "effect":
      return playedCard(f.value);
    case "queued_played":
      return playRef(f.value, f.detail) ?? { kind: "ability", id: f.value };
    case "leader":
      return f.detail === "unlocked" || f.detail === "purged" ? { kind: "leader", id: f.value } : null;
    default:
      return null;
  }
}

/** Whether the entry's own headline is news, and the card it names. */
function headlineNews(a: ActivityEntry["activity"], own: ReadonlySet<string>): { card: NoticeCard | null } | null {
  if (a.kind === "godmode" || own.has(a.actor_id ?? "")) return null;
  switch (a.action) {
    case "tactical.activate":
      return { card: null };
    case "explore.draw":
    case "explore.resolve":
      // Resolving a card the table has already seen is not a second event.
      if (a.action === "explore.resolve" && !a.facts.some((f) => f.type === "card_revealed")) return null;
      return { card: a.subject ? { kind: "explore", id: a.subject } : null };
    case "objective.reveal":
      // The feed holds this entry back until the card has turned on this screen (`revealScreen.ts`).
      return { card: a.subject ? { kind: "objective", id: a.subject } : null };
    case "component.use":
    case "tactical.component": {
      const card = playedCard(a.subject, a.detail);
      return card && { card };
    }
    default:
      return null;
  }
}

export type NoticeInput = {
  entries: readonly ActivityEntry[];
  /** Rolls outside combat whose dice have landed. */
  rolls: readonly TableRoll[];
  /** Reaction windows that closed. */
  results: readonly WindowResultData[];
  /** Notices of older entries that `trimNews` let go. */
  missed: number;
};

export type NoticeText = {
  /** The players at this screen: their own moves are no news to them. */
  own: ReadonlySet<string>;
  /** The viewer's exploration window is open and shows their drawn card already. */
  exploring: boolean;
  ctx: ActivityContext;
  resolvers: WindowStoryResolvers;
};

type Draft = Notice & { players: ReadonlySet<string> };

/** One entry -> at most one notice: the headline when it is news, then the facts it does not name. */
function entryDraft(entry: ActivityEntry, text: NoticeText): Draft | null {
  const a = entry.activity;
  if (a.kind === "godmode") return null;
  const parts: ReactNode[] = [];
  const cards: NoticeCard[] = [];
  const said = new Set<string>();
  const say = (part: ReactNode, card: NoticeCard | null) => {
    parts.push(part);
    if (!card) return;
    said.add(card.id);
    if (hintFor(card.kind, card.id)) cards.push(card);
  };
  const headline = headlineNews(a, text.own);
  if (headline) say(describeActivity(a, text.ctx).headline, headline.card);
  for (const fact of a.facts) {
    const card = factCard(fact, a, text.own);
    if (!card || said.has(card.id)) continue;
    if (fact.type === "card_revealed" && text.exploring && text.own.has(fact.player_id ?? "")) continue;
    // The same sentence the feed heads an unlabelled entry with: who did what.
    say(describeActivity({ ...a, action: "update", facts: [fact] }, text.ctx).headline, card);
  }
  if (parts.length === 0) return null;
  const players = new Set([a.actor_id, ...a.facts.map((f) => f.player_id)].filter((id): id is string => !!id));
  return { id: `entry:${entry.seq}`, kind: "event", parts, cards, more: 0, players };
}

/**
 * Everything that arrived together -> notices, oldest first. One play is one notice: a roll and the
 * result of its reaction window join the entry they belong to.
 */
export function buildNotices(input: NoticeInput, text: NoticeText): Notice[] {
  const drafts = input.entries
    .map((entry) => entryDraft(entry, text))
    .filter((draft): draft is Draft => draft !== null);
  const alone: Notice[] = [];
  const latest = (test: (d: Draft) => boolean) => [...drafts].reverse().find(test);
  for (const roll of input.rolls) {
    const home = latest((d) => d.players.has(roll.playerId)) ?? (drafts.length === 1 ? drafts[0] : null);
    const said = `${playerName(text.ctx, roll.playerId)}: ${[roll.label, roll.summary].filter(Boolean).join(" - ")}`;
    if (home) home.parts.push(said);
    else alone.push({ id: `roll:${roll.seq}`, kind: "event", parts: [said], cards: [], more: 0 });
  }
  for (const result of input.results) {
    const said = windowResultNotice(result, text.resolvers);
    const home = latest(
      (d) => d.cards.some((c) => c.id === result.cardId) || result.playedBy.some((id) => d.players.has(id)),
    );
    // A pause only says that somebody played; the entry has already named the card.
    if (home && result.kind === "sabotage") home.parts.push(said);
    else if (!home && (result.kind === "sabotage" || result.playedBy.length > 0 || drafts.length === 0))
      alone.push({ id: `window:${result.seq}`, kind: "event", parts: [said], cards: [], more: 0 });
  }
  const notices = [...drafts.map(({ players: _players, ...notice }) => notice), ...alone];
  return notices.map((notice, i) => (i === 0 ? { ...notice, more: input.missed } : notice));
}

/** The newest `NEWS_KEPT` entries that are news, and how many older ones were let go (for "+N"). */
export function trimNews(entries: readonly ActivityEntry[], text: NoticeText) {
  const news = entries.filter((entry) => entryDraft(entry, text) !== null);
  const missed = Math.max(0, news.length - NEWS_KEPT);
  return { entries: news.slice(missed), missed };
}

/**
 * The private messages about the viewer's own plays that came back, out of the last few the server
 * keeps. They carry no number, so the new ones are what follows the longest known run.
 */
export function newMessages(before: readonly string[], now: readonly string[]): string[] {
  if (now.every((text, i) => before[i] === text)) return []; // the same, or an Undo took some away
  for (let known = Math.min(before.length, now.length); known > 0; known -= 1) {
    if (before.slice(-known).every((text, i) => now[i] === text)) return now.slice(known);
  }
  return [...now];
}

/* ------------------------------------------------------------------------ one at a time ---- */

export type NoticeQueue = {
  current: (Notice & { since: number }) | null;
  waiting: readonly Notice[];
};

export const EMPTY_QUEUE: NoticeQueue = { current: null, waiting: [] };

const isEvent = (notice: Notice) => notice.kind === "event";
const show = (notice: Notice, now: number) => ({ ...notice, since: now });

/**
 * New notices join the queue. An answer to the viewer (a refusal, a private message) comes at once
 * and is never counted away; more than `NOTICE_MAX_WAITING` events become the newest one. What had
 * less than its time on the screen waits for another turn.
 */
export function pushNotices(queue: NoticeQueue, fresh: readonly Notice[], now: number): NoticeQueue {
  const { current } = queue;
  const answers = queue.waiting.filter((n) => !isEvent(n));
  const [first, ...others] = fresh.filter((n) => !isEvent(n));
  let events = [...queue.waiting.filter(isEvent), ...fresh.filter(isEvent)];
  const unread = current && now - current.since < NOTICE_MIN_MS ? current : null;
  const unreadEvent = unread && isEvent(unread) ? unread : null;
  let newest = false;
  if (events.length > NOTICE_MAX_WAITING) {
    const left = [...(unreadEvent ? [unreadEvent] : []), ...events.slice(0, -1)];
    events = [{ ...events[events.length - 1], more: left.reduce((sum, n) => sum + n.more + 1, 0) }];
    newest = true;
  }
  if (first) {
    const back = unread && !(newest && unreadEvent) ? [unread] : [];
    return { current: show(first, now), waiting: [...back.filter((n) => !isEvent(n)), ...answers, ...others, ...back.filter(isEvent), ...events] };
  }
  return { current: newest && current && isEvent(current) ? null : current, waiting: [...answers, ...events] };
}

/**
 * The queue at the moment `now`. `held` = the pointer or the focus is on the notice; `blocked` =
 * dice are rolling or a scene plays, so no event may start.
 */
export function advanceNotices(
  queue: NoticeQueue,
  now: number,
  { held, blocked }: { held: boolean; blocked: boolean },
): NoticeQueue {
  const next = queue.waiting.findIndex((n) => !blocked || !isEvent(n));
  const { current } = queue;
  if (current) {
    if (held) return queue;
    if (now - current.since < (next >= 0 ? NOTICE_MIN_MS : NOTICE_MS)) return queue;
  }
  if (next < 0) return current ? { ...queue, current: null } : queue;
  return {
    current: show(queue.waiting[next], now),
    waiting: queue.waiting.filter((_, i) => i !== next),
  };
}
