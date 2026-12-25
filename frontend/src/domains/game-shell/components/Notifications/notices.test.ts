import { createElement, Fragment } from "react";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { Activity, ActivityEntry } from "@/api/useBoardEditor";
import type { TableRoll, WindowResultData } from "@/entities/data/types";
import type { ActivityFactType } from "@/entities/data/activity.gen";
import { feedBeforeReveal } from "@/state/revealScreen";
import type { ActivityContext } from "../ActivityPanel/describeActivity";
import { isNewsFact } from "../ActivityPanel/activityNews";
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
  type NoticeInput,
  type NoticeQueue,
  type NoticeText,
} from "./notices";

const person = (faction_name: string) => ({ faction: null, color: null, display_name: faction_name, faction_name, is_bot: false });
const ctx: ActivityContext = {
  players: { p1: person("Sol"), p2: person("Hacan") },
  systemName: (pos) => (pos === "12" ? "Arinam" : pos),
  systemHint: () => "",
};
const entry = (seq: number, over: Partial<Activity>): ActivityEntry =>
  ({
    seq,
    is_current: true,
    created_at: null,
    activity: {
      kind: "tactical", action: "update", actor_id: "p2", target_id: null, subject: null, detail: null,
      round: 1, phase: "action", facts: [], ...over,
    },
  }) as ActivityEntry;
const facts = (...list: Record<string, unknown>[]) =>
  list.map((f) => ({ player_id: "p2", value: null, detail: null, delta: null, ...f })) as unknown as Activity["facts"];
const roll = (over: Partial<TableRoll> = {}): TableRoll => ({
  seq: 1, kind: "fracture", playerId: "p2", label: "The Fracture", dice: [10], hitsOn: null, hitValues: [1, 10],
  summary: "rolled 10: it opens", ...over,
});
const result = (over: Partial<WindowResultData>): WindowResultData => ({
  seq: 1, kind: "pause", label: "After ships move", cardId: null, playedBy: [], cancelled: null, ...over,
});
const viewer = (over: { own?: string[]; exploring?: boolean } = {}): NoticeText => ({
  own: new Set(over.own ?? ["p1"]),
  exploring: over.exploring ?? false,
  ctx,
  resolvers: { player: (id) => ctx.players[id]?.faction_name ?? id, component: (id) => (id === "dh1" ? "Direct Hit" : id) },
});
const news = (input: Partial<NoticeInput>, over: { own?: string[]; exploring?: boolean } = {}) =>
  buildNotices({ entries: [], rolls: [], results: [], missed: 0, ...input }, viewer(over));
const text = (notice: Notice) =>
  render(createElement(Fragment, null, ...notice.parts.map((part, i) => createElement("p", { key: i }, part)))).container
    .textContent;

describe("what the notice tells (spec 1.4, 1.6, 1.7)", () => {
  it("one play is one notice: an agent, an explored card, a breakthrough with its roll", () => {
    const agent = news({
      entries: [
        entry(1, {
          facts: facts(
            { type: "leader", value: "hacanagent", detail: "exhausted" },
            { type: "effect", player_id: "p1", value: "leaders:hacanagent" },
            { type: "ability_used", value: "leaders:hacanagent", detail: "2 trade goods" },
            { type: "card_revealed", value: "crf1", detail: "drawn" },
          ),
        }),
      ],
    });
    expect(agent).toHaveLength(1);
    expect(text(agent[0])).toContain("Carth of Golden Sands");
    expect(agent[0].cards).toContainEqual({ kind: "explore", id: "crf1" });

    const explored = news({
      entries: [
        entry(2, {
          kind: "exploration", action: "explore.draw", subject: "crf1", detail: "lodor",
          facts: facts({ type: "explore_card", value: "crf1" }, { type: "card_revealed", value: "crf1", detail: "drawn" }),
        }),
      ],
    });
    expect(explored).toHaveLength(1);
    expect(explored[0].parts).toHaveLength(1);
    expect(text(explored[0])).toMatch(/Hacan explored Lodor: /);

    const breakthrough = news({
      entries: [entry(3, { facts: facts({ type: "breakthrough_unlocked", value: "hacanbt" }) })],
      rolls: [roll()],
    });
    expect(breakthrough).toHaveLength(1);
    expect(text(breakthrough[0])).toMatch(/Hacan unlocked .+Hacan: The Fracture - rolled 10: it opens/);
  });

  it("a system activation says who and where", () => {
    const [notice] = news({ entries: [entry(1, { action: "tactical.activate", subject: "12" })] });
    expect(text(notice)).toBe("Hacan activated Arinam");
  });

  it("the speaker's reveal names the objective once, after the card has turned on this screen (T-0944)", () => {
    const reveal = entry(7, {
      kind: "scoring", action: "objective.reveal", subject: "corner",
      facts: facts({ type: "objective_revealed", value: "corner", player_id: null }),
    });
    const feed = { entries: [reveal], players: {}, current_seq: 7 };
    const shown = (held: Parameters<typeof feedBeforeReveal>[1]) => news({ entries: feedBeforeReveal(feed, held).entries });
    expect(shown({ round: 1, late: false })).toEqual([]);
    const [notice, ...others] = shown(null);
    expect(others).toEqual([]);
    expect(text(notice)).toBe("Hacan revealed Corner the Market");
    expect(notice.cards).toEqual([{ kind: "objective", id: "corner" }]);
    expect(news({ entries: [reveal] }, { own: ["p2"] })).toEqual([]);
  });

  it("the viewer's own move gives none - except what it turned up: a card, a roll", () => {
    const own = { actor_id: "p1" };
    const mine = { player_id: "p1" };
    expect(
      news({
        entries: [
          entry(1, { ...own, action: "tactical.activate", subject: "12" }),
          entry(2, { ...own, action: "component.use", subject: "solagent", detail: "leader" }),
          entry(3, { ...own, facts: facts({ ...mine, type: "breakthrough_unlocked", value: "solbt" }) }),
          entry(4, { ...own, facts: facts({ ...mine, type: "action_card", value: "dh1" }) }),
        ],
      }),
    ).toEqual([]);
    const reveal = entry(5, { ...own, facts: facts({ ...mine, type: "card_revealed", value: "crf1", detail: "drawn" }) });
    expect(news({ entries: [reveal] })).toHaveLength(1);
    // The exploration window shows that card already, while there is something to choose.
    expect(news({ entries: [reveal] }, { exploring: true })).toEqual([]);
    expect(news({ rolls: [roll({ playerId: "p1" })] })).toHaveLength(1);
  });

  it("movement, payments, trade, votes and passes stay in Activity", () => {
    const quiet = [
      entry(1, { action: "tactical.move", subject: "12", facts: facts({ type: "moved", value: "cruiser", delta: 1, detail: "12" }) }),
      entry(2, { facts: facts({ type: "planet_exhausted", value: "lodor" }, { type: "tg", delta: -2 }) }),
      entry(3, { kind: "economy", action: "transaction", target_id: "p1" }),
      entry(4, { kind: "turn", action: "agenda.vote", subject: "for" }),
      entry(5, { kind: "turn", action: "turn.pass" }),
      entry(6, { kind: "turn", action: "reactions.passed", facts: facts({ type: "reactions_passed", detail: "After ships move" }) }),
      entry(7, { kind: "exploration", action: "explore.resolve", subject: "crf1" }),
      entry(8, { kind: "godmode", action: "godmode.edit", facts: facts({ type: "action_card", value: "dh1" }) }),
    ];
    expect(news({ entries: quiet })).toEqual([]);
  });

  it("one commit that explores two planets names both planets and their cards in one notice", () => {
    const two = entry(9, {
      kind: "exploration",
      action: "explore.resolve",
      subject: "crf7",
      facts: facts(
        { type: "explore_card", value: "crf1", detail: "cultural", planet: "corneeq", player_id: "p2" },
        { type: "card_revealed", value: "crf1", detail: "drawn", planet: "corneeq", position: "33", player_id: "p2" },
        { type: "explore_card", value: "crf7", detail: "cultural", planet: "resculon", player_id: "p2" },
        { type: "card_revealed", value: "crf7", detail: "drawn", planet: "resculon", position: "33", player_id: "p2" },
        { type: "relic_fragment", value: "crf1", player_id: "p2" },
        { type: "relic_fragment", value: "crf7", player_id: "p2" },
      ),
    });
    const [notice] = news({ entries: [two] });
    expect(notice.parts.length).toBeGreaterThanOrEqual(2);
    expect(text(notice)).toContain("Corneeq");
    expect(text(notice)).toContain("Resculon");
    expect(notice.cards).toContainEqual({ kind: "explore", id: "crf1" });
    expect(notice.cards).toContainEqual({ kind: "explore", id: "crf7" });
  });

  it("three planets explored in one commit stay one readable notice, every card with its hover", async () => {
    const three = entry(10, {
      kind: "exploration",
      action: "explore.resolve",
      subject: "ds",
      detail: "Gained 1 technology.",
      facts: facts(
        { type: "explore_card", value: "crf1", detail: "cultural", planet: "corneeq", player_id: "p2" },
        { type: "card_revealed", value: "crf1", detail: "drawn", planet: "corneeq", position: "33", player_id: "p2" },
        { type: "explore_card", value: "aw1", detail: "industrial", planet: "resculon", player_id: "p2" },
        { type: "card_revealed", value: "aw1", detail: "drawn", planet: "resculon", position: "33", player_id: "p2" },
        { type: "explore_card", value: "ds", detail: "cultural", planet: "lodor", player_id: "p2" },
        { type: "card_revealed", value: "ds", detail: "drawn", planet: "lodor", position: "33", player_id: "p2" },
      ),
    });
    const [notice] = news({ entries: [three] });
    expect(notice.parts.length).toBeGreaterThanOrEqual(3);
    const body = text(notice);
    for (const name of ["Corneeq", "Resculon", "Lodor", "Cultural Relic Fragment", "Abandoned Warehouses", "Dyson Sphere"]) {
      expect(body).toContain(name);
    }
    expect(notice.cards).toEqual(
      expect.arrayContaining([
        { kind: "explore", id: "crf1" },
        { kind: "explore", id: "aw1" },
        { kind: "explore", id: "ds" },
      ]),
    );
    const view = render(createElement(Fragment, null, ...notice.parts));
    const named = within(view.container).getByText("Abandoned Warehouses");
    expect(named.tagName).toBe("I");
    expect(named).toHaveAttribute("tabindex", "0");
    await userEvent.hover(named);
    expect(await screen.findByText(/You may gain 2 commodities/)).toBeTruthy();
  });

  it("its own fact list is a subset of the news facts (T-0926)", () => {
    const samples: [ActivityFactType, Record<string, unknown>][] = [
      ["card_revealed", { value: "crf1", detail: "drawn" }],
      ["action_card", { value: "sabo1" }],
      ["breakthrough_unlocked", { value: "hacanbt" }],
      ["ability_used", { value: "leaders:hacanagent" }],
      ["effect", { value: "leaders:hacanagent" }],
      ["queued_played", { value: "sabo1", detail: "action_card" }],
      ["leader", { value: "hacanagent", detail: "unlocked" }],
    ];
    for (const [type, data] of samples) {
      expect(isNewsFact(type), type).toBe(true);
      const [notice] = news({
        entries: [entry(1, { action: "update", facts: facts({ type, player_id: "p2", ...data }) })],
      });
      expect(notice, type).toBeDefined();
    }
  });

  it("a relic is not repeated here: it has its own scene", () => {
    expect(news({ entries: [entry(1, { facts: facts({ type: "relic", value: "obsidian" }) })] })).toEqual([]);
  });

  it("the result of a reaction window joins the play it belongs to", () => {
    const play = entry(1, { action: "update", facts: facts({ type: "action_card", value: "dh1" }) });
    const cancelled = news({
      entries: [play],
      results: [result({ kind: "sabotage", cardId: "dh1", playedBy: ["p1"], cancelled: true })],
    });
    expect(cancelled).toHaveLength(1);
    expect(text(cancelled[0])).toMatch(/Hacan played Direct Hit.*Sol cancelled Direct Hit\./);
    // A pause only says that somebody played: the entry has named the card.
    const queued = entry(2, { kind: "turn", action: "reactions.passed", facts: facts({ type: "queued_played", value: "dh1", detail: "action_card" }) });
    const played = news({ entries: [queued], results: [result({ playedBy: ["p2"] })] });
    expect(played).toHaveLength(1);
    expect(text(played[0])).toBe("Hacan played Direct Hit");
    expect(news({ results: [result({})] }).map(text)).toEqual(["Nobody reacted (After ships move)."]);
  });
});

const notice = (id: string, kind: Notice["kind"] = "event"): Notice => ({ id, kind, parts: [id], cards: [], more: 0 });
const free = { held: false, blocked: false };

describe("one at a time (spec 1.3, 1.5)", () => {
  const five = ["a", "b", "c", "d", "e"].map((id) => notice(id));

  it("each stays about 5 s, at least 2 s when another waits", () => {
    let queue = advanceNotices(pushNotices(EMPTY_QUEUE, [notice("a"), notice("b")], 0), 0, free);
    expect(queue.current?.id).toBe("a");
    expect(advanceNotices(queue, NOTICE_MIN_MS - 1, free)).toBe(queue);
    queue = advanceNotices(queue, NOTICE_MIN_MS, free);
    expect(queue.current?.id).toBe("b");
    expect(advanceNotices(queue, NOTICE_MIN_MS + NOTICE_MS - 1, free)).toBe(queue);
    expect(advanceNotices(queue, NOTICE_MIN_MS + NOTICE_MS, free).current).toBeNull();
  });

  it.each([
    ["together", [five]],
    ["one after the other", five.map((n) => [n])],
  ])("five quick events %s: the newest with +4", (_, batches) => {
    let queue: NoticeQueue = EMPTY_QUEUE;
    batches.forEach((batch, i) => {
      queue = advanceNotices(pushNotices(queue, batch, i * 10), i * 10, free);
    });
    expect(queue.current).toMatchObject({ id: "e", more: 4 });
    expect(queue.waiting).toEqual([]);
  });

  it("a refusal comes at once, also while a scene plays, and is never counted away", () => {
    let queue = advanceNotices(pushNotices(EMPTY_QUEUE, [notice("a")], 0), 0, free);
    queue = pushNotices(queue, [notice("no", "error")], 500);
    expect(queue.current?.id).toBe("no");
    expect(queue.waiting.map((n) => n.id)).toEqual(["a"]); // nobody could read it yet
    queue = pushNotices(queue, five, 600);
    expect(queue.current?.id).toBe("no");
    expect(queue.waiting).toMatchObject([{ id: "e", more: 5 }]);
    const blocked = advanceNotices(pushNotices(EMPTY_QUEUE, [notice("a"), notice("no", "error")], 0), 0, { held: false, blocked: true });
    expect(blocked.current?.id).toBe("no");
  });

  it("a second refusal within 2 s: the first one comes back, before the older events", () => {
    let queue = pushNotices({ ...EMPTY_QUEUE, waiting: [notice("a")] }, [notice("no", "error")], 0);
    queue = pushNotices(queue, [notice("also no", "error")], 500);
    expect(queue.current?.id).toBe("also no");
    expect(queue.waiting.map((n) => n.id)).toEqual(["no", "a"]);
    queue = advanceNotices(queue, 500 + NOTICE_MIN_MS, { held: false, blocked: true });
    expect(queue.current?.id).toBe("no");
    // Read long enough: it does not come back.
    queue = pushNotices(queue, [notice("third", "error")], 500 + 2 * NOTICE_MIN_MS);
    expect(queue.waiting.map((n) => n.id)).toEqual(["a"]);
  });

  it("a long scene keeps only the newest news and still counts all of it", () => {
    const activated = (seq: number) => entry(seq, { action: "tactical.activate", subject: "12" });
    const quiet = entry(99, { action: "turn.pass" });
    const all = [...Array.from({ length: NEWS_KEPT + 8 }, (_, i) => activated(i + 1)), quiet];
    const { entries, missed } = trimNews(all, viewer());
    expect(entries).toHaveLength(NEWS_KEPT);
    expect(missed).toBe(8);
    const queue = advanceNotices(pushNotices(EMPTY_QUEUE, news({ entries, missed }), 0), 0, free);
    expect(queue.current).toMatchObject({ id: `entry:${NEWS_KEPT + 8}`, more: NEWS_KEPT + 7 });
  });

  it("the pointer keeps it open", () => {
    const queue = advanceNotices(pushNotices(EMPTY_QUEUE, [notice("a"), notice("b")], 0), 0, free);
    expect(advanceNotices(queue, 60_000, { held: true, blocked: false })).toBe(queue);
  });
});

describe("private messages about the viewer's own plays", () => {
  it("finds the new ones in the short list the server keeps", () => {
    expect(newMessages([], ["a"])).toEqual(["a"]);
    expect(newMessages(["a", "b"], ["a", "b"])).toEqual([]);
    expect(newMessages(["a", "b", "c", "d"], ["b", "c", "d", "e"])).toEqual(["e"]);
    expect(newMessages(["a"], ["a", "a"])).toEqual(["a"]);
    expect(newMessages(["a", "b"], ["a"])).toEqual([]); // Undo
    expect(newMessages(["a"], [])).toEqual([]); // "Got it"
  });
});
