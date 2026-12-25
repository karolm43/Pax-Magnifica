import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { useActivityFeed } from "@/api/useBoardEditor";
import { useGameState } from "@/api/useGameState";
import { DEFAULT_GAME_ID } from "@/config";
import { useAfterDice, useDiceGate } from "@/domains/dice/diceGate";
import { useTableRollNews } from "@/domains/dice/tableRolls";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { humanHandOwners } from "@/domains/offers/handReactions";
import type { WindowResultData } from "@/entities/data/types";
import type { ActivityEntry } from "@/api/useBoardEditor";
import { useAppStore } from "@/state/appStore";
import { useGameData } from "@/state/useGameContext";
import { useActivityContext } from "../ActivityPanel/useActivityContext";
import { returnedPlayText, useWindowStoryResolvers } from "../BottomHandDock/windowStory";
import { useHeroFx } from "../KeyMoments/heroBoardFx";
import { useInlineRefusal } from "./inlineRefusal";
import {
  advanceNotices,
  buildNotices,
  EMPTY_QUEUE,
  newMessages,
  NEWS_KEPT,
  NOTICE_MIN_MS,
  NOTICE_MS,
  pushNotices,
  trimNews,
  type Notice,
  type NoticeText,
} from "./notices";

let messages = 0;
/** An answer to this viewer only: a refusal, a hint, a private message. */
const answer = (text: string, kind: "error" | "info"): Notice => {
  messages += 1;
  return { id: `message:${messages}`, kind, parts: [text], cards: [], more: 0 };
};

/** The queue with its clock. `blocked` = a scene plays: no event may start. */
export function useNoticeQueue(blocked: boolean) {
  const [queue, setQueue] = useState(EMPTY_QUEUE);
  const [held, setHeld] = useState(false);
  const push = useCallback((fresh: readonly Notice[]) => {
    if (fresh.length > 0) setQueue((q) => pushNotices(q, fresh, Date.now()));
  }, []);
  /** Undo: what happened after that step is no longer news. Answers to the viewer stay. */
  const dropEvents = useCallback(() => {
    setQueue((q) => ({
      current: q.current?.kind === "event" ? null : q.current,
      waiting: q.waiting.filter((n) => n.kind !== "event"),
    }));
  }, []);
  const close = useCallback(() => setQueue((q) => ({ ...q, current: null })), []);

  const id = queue.current?.id;
  // The box is gone without a mouseleave when the next notice takes its place.
  useEffect(() => setHeld(false), [id]);
  useEffect(() => {
    if (!queue.current && queue.waiting.length === 0) return;
    const step = () => setQueue((q) => advanceNotices(q, Date.now(), { held, blocked }));
    step();
    const age = queue.current ? Date.now() - queue.current.since : 0;
    const timers = [NOTICE_MIN_MS, NOTICE_MS].map((ms) => window.setTimeout(step, Math.max(0, ms - age)));
    return () => timers.forEach((timer) => window.clearTimeout(timer));
  }, [queue, held, blocked]);

  return { current: queue.current, held, push, dropEvents, close, hold: setHeld };
}

type NoticeSink = Pick<ReturnType<typeof useNoticeQueue>, "current" | "push" | "close">;

/**
 * Refused actions and hints (`setNotice`). One that the open window already shows next to its own
 * action is dropped for good. Returns whether the current notice is such a repeat.
 */
export function useAppMessages({ current, push, close }: NoticeSink): boolean {
  const notice = useAppStore((s) => s.notice);
  const clearNotice = useAppStore((s) => s.clearNotice);
  const taken = useRef<unknown>(null);
  useEffect(() => {
    if (!notice) return;
    if (taken.current !== notice) {
      taken.current = notice;
      push([answer(notice.text, notice.kind)]);
    }
    // Cleared here, so the same text can come again after the next refused action.
    const timer = window.setTimeout(clearNotice, 80);
    return () => window.clearTimeout(timer);
  }, [notice, clearNotice, push]);

  const inline = useInlineRefusal((s) => s.text);
  const repeated = current?.kind === "error" && current.parts[0] === inline;
  useEffect(() => {
    if (repeated) close();
  }, [repeated, close]);
  return repeated;
}

/** Whether a relic or a key moment plays: plain notices wait until it ends. */
export function useSceneRunning(): boolean {
  const relic = useDiceGate((s) => s.relic);
  const moment = useHeroFx((s) => s.stageBusy);
  return relic || moment;
}

type Inbox = { entries: readonly ActivityEntry[]; results: readonly WindowResultData[]; missed: number };
const NOTHING: Inbox = { entries: [], results: [], missed: 0 };

/**
 * What happened at the table, from the Activity feed, the landed table rolls and the closed reaction
 * windows. It gathers until the dice have landed and the scene is over, so one play becomes one
 * notice. What was there when the page opened is not news; an Undo starts again from its step.
 */
export function useTableNews(
  { push, dropEvents }: Pick<ReturnType<typeof useNoticeQueue>, "push" | "dropEvents">,
  sceneRunning: boolean,
) {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const { data: feed } = useActivityFeed();
  const { data: me } = useNetworkMe();
  const players = useGameData()?.playerData;
  const ctx = useActivityContext(feed?.players);
  const resolvers = useWindowStoryResolvers();
  const own = useMemo(() => new Set(humanHandOwners(me, feed?.players)), [me, feed?.players]);

  const [inbox, setInbox] = useState(NOTHING);
  const landed = useTableRollNews((s) => s.landed);
  const rolling = useTableRollNews((s) => s.rolling);

  const seen = useRef<number | null>(null);
  useEffect(() => {
    if (!feed || me === undefined) return;
    const head = feed.current_seq ?? feed.entries.at(-1)?.seq ?? 0;
    const since = seen.current;
    seen.current = head;
    if (since === null) return;
    if (head < since) {
      setInbox(NOTHING);
      dropEvents();
      return;
    }
    const fresh = feed.entries.filter((e) => e.seq > since && e.seq <= head);
    if (fresh.length > 0) setInbox((box) => ({ ...box, entries: [...box.entries, ...fresh] }));
  }, [feed, me, dropEvents]);

  const result = gameState?.lastWindowResult ?? null;
  const seenResult = useRef<number | undefined>(undefined);
  useEffect(() => {
    if (gameState === undefined) return;
    const since = seenResult.current;
    seenResult.current = result?.seq ?? 0;
    if (!result || since === undefined || result.seq <= since) return;
    setInbox((box) => ({ ...box, results: [...box.results, result] }));
  }, [gameState, result]);

  // The viewer's own play that came back: only their own preferences carry it.
  const seenMessages = useRef(new Map<string, readonly string[]>());
  useEffect(() => {
    if (me === undefined) return;
    for (const player of players ?? []) {
      const id = player.discordId;
      if (!own.has(id)) continue;
      const now = (player.reactionPrefs?.notices ?? []).filter((n) => n.actor === id).map((n) => n.reason);
      const before = seenMessages.current.get(id);
      seenMessages.current.set(id, now);
      if (!before) continue;
      const texts = newMessages(before, now).map((reason) => returnedPlayText(reason, resolvers));
      push(texts.filter((text): text is string => text !== null).map((text) => answer(text, "info")));
    }
  }, [players, own, me, resolvers, push]);

  const last = inbox.entries.at(-1)?.seq ?? 0;
  const count = inbox.entries.length + inbox.results.length + landed.length;
  const afterDice = useAfterDice(count > 0 ? `${last}:${count}` : "");
  const ready = count > 0 && afterDice && !rolling && !sceneRunning;
  const exploring = gameState?.activeExploration != null;
  const text = useMemo<NoticeText>(() => ({ own, exploring, ctx, resolvers }), [own, exploring, ctx, resolvers]);
  useEffect(() => {
    if (ready) {
      push(buildNotices({ ...inbox, rolls: landed }, text));
      setInbox(NOTHING);
      useTableRollNews.setState({ landed: [] });
    } else if (inbox.entries.length > NEWS_KEPT) {
      setInbox((box) => {
        const { entries, missed } = trimNews(box.entries, text);
        return { ...box, entries, missed: box.missed + missed };
      });
    }
  }, [ready, inbox, landed, text, push]);
}
