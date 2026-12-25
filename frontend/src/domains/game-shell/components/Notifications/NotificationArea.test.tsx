import { StrictMode } from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Activity, ActivityEntry, ActivityFeed } from "@/api/useBoardEditor";
import { useDiceGate } from "@/domains/dice/diceGate";
import { useTableRollNews } from "@/domains/dice/tableRolls";
import type { TableRoll, WindowResultData } from "@/entities/data/types";
import { getActionCard } from "@/entities/lookup/actionCards";
import { useAppStore } from "@/state/appStore";
import { useHeroFx } from "../KeyMoments/heroBoardFx";
import { setInlineRefusal } from "./inlineRefusal";
import { NotificationArea } from "./NotificationArea";

type Prefs = { notices: { category: string; actor: string; reason: string }[] };
const game = vi.hoisted(() => ({
  feed: undefined as unknown,
  result: null as unknown,
  players: [] as unknown[],
}));

vi.mock("@/api/useBoardEditor", () => ({ useActivityFeed: () => ({ data: game.feed }) }));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: { lastWindowResult: game.result } }) }));
vi.mock("@/domains/network/useNetworkMe", () => ({ useNetworkMe: () => ({ data: { network: true, player_id: "p1" } }) }));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => ({ playerData: game.players }) }));
vi.mock("../ActivityPanel/useActivityContext", () => ({
  useActivityContext: (players: ActivityFeed["players"]) => ({
    players: players ?? {}, systemName: (pos: string) => pos, systemHint: () => "",
  }),
}));

const person = (display_name: string) => ({ faction: null, color: null, display_name, is_bot: false });
const played = (seq: number, card = "dh1", by = "p2"): ActivityEntry =>
  ({
    seq, is_current: true, created_at: null,
    activity: {
      kind: "misc", action: "update", actor_id: by, target_id: null, subject: null, detail: null, round: 1, phase: "action",
      facts: [{ type: "action_card", player_id: by, value: card, detail: null, delta: null }],
    } as unknown as Activity,
  }) as ActivityEntry;
const setFeed = (entries: ActivityEntry[], current_seq: number | null = entries.at(-1)?.seq ?? 0) => {
  game.feed = { entries, current_seq, players: { p1: person("Ala"), p2: person("Ola") } };
};
// A function: the same element twice would not render again.
const area = () => (
  <StrictMode>
    <MemoryRouter>
      <NotificationArea />
    </MemoryRouter>
  </StrictMode>
);
const wait = (ms: number) => act(() => void vi.advanceTimersByTime(ms));
const notice = () => screen.queryByRole("status")?.textContent ?? null;
/** After the grace in which the dice of the same step may still arrive. */
const GRACE = 400;

beforeEach(() => {
  vi.useFakeTimers();
  setFeed([played(1)]);
  game.result = null;
  game.players = [];
  useAppStore.setState({ notice: null });
  useDiceGate.setState({ until: 0, scene: false, relic: false });
  useHeroFx.setState({ stageBusy: false });
  useTableRollNews.setState({ landed: [], rolling: false });
  setInlineRefusal(null);
});
afterEach(() => void vi.useRealTimers());

describe("the one notice at the top (T-0908)", () => {
  it("what was there when the page opened is not news; a new event is told once and leaves", () => {
    const view = render(area());
    wait(GRACE);
    expect(notice()).toBeNull();
    setFeed([played(1), played(2)]);
    view.rerender(area());
    wait(GRACE);
    expect(notice()).toBe("Ola played Direct Hit");
    expect(screen.getAllByRole("status")).toHaveLength(1);
    expect(screen.queryByRole("button")).toBeNull(); // nothing to answer
    wait(5100);
    expect(notice()).toBeNull();
  });

  it("the pointer or the focus keeps it and shows the text of the card", () => {
    const view = render(area());
    setFeed([played(1), played(2)]);
    view.rerender(area());
    wait(GRACE);
    fireEvent.mouseEnter(screen.getByRole("status"));
    wait(60_000);
    expect(notice()).toContain(getActionCard("dh1")!.text.slice(0, 20));
    fireEvent.mouseLeave(screen.getByRole("status"));
    wait(100);
    expect(notice()).toBeNull();
    setFeed([played(1), played(2), played(3)]);
    view.rerender(area());
    wait(GRACE);
    act(() => screen.getByRole("status").focus());
    wait(60_000);
    expect(notice()).not.toBeNull();
  });

  it("Undo: a notice of the undone step goes, and the next step is news again", () => {
    const view = render(area());
    setFeed([played(1), played(2)]);
    view.rerender(area());
    wait(GRACE);
    setFeed([played(1), played(2)], 1);
    view.rerender(area());
    expect(notice()).toBeNull();
    wait(GRACE);
    expect(notice()).toBeNull();
    setFeed([played(1), played(2, "sabo1")]);
    view.rerender(area());
    wait(GRACE);
    expect(notice()).toBe("Ola played Sabotage");
  });

  it("a result waits for the dice, and the roll joins the play it belongs to", () => {
    const view = render(area());
    useTableRollNews.setState({ rolling: true });
    setFeed([played(1), played(2)]);
    view.rerender(area());
    wait(3000);
    expect(notice()).toBeNull();
    const roll = { seq: 1, playerId: "p2", label: "Direct Hit", summary: "rolled 7", dice: [7] } as TableRoll;
    act(() => useTableRollNews.setState({ rolling: false, landed: [roll] }));
    wait(GRACE);
    expect(notice()).toBe("Ola played Direct HitOla: Direct Hit - rolled 7");
  });

  it.each([
    ["a relic scene", () => useDiceGate.setState({ relic: true }), () => useDiceGate.setState({ relic: false })],
    ["a key moment", () => useHeroFx.setState({ stageBusy: true }), () => useHeroFx.setState({ stageBusy: false })],
  ])("waits until %s is over; a refusal does not wait", (_, start, end) => {
    const view = render(area());
    act(start);
    setFeed([played(1), played(2)]);
    view.rerender(area());
    wait(5000);
    expect(notice()).toBeNull();
    act(() => useAppStore.getState().setNotice("Not your turn.", "error"));
    expect(notice()).toContain("Not your turn.");
    wait(5100);
    act(end);
    wait(GRACE);
    expect(notice()).toBe("Ola played Direct Hit");
  });

  it("a play and its roll during a scene are one notice after it; one that waits does not start in a scene", () => {
    const view = render(area());
    act(() => useDiceGate.setState({ relic: true }));
    setFeed([played(1), played(2)]);
    view.rerender(area());
    wait(GRACE);
    const roll = { seq: 1, playerId: "p2", label: "Direct Hit", summary: "rolled 7", dice: [7] } as TableRoll;
    act(() => useTableRollNews.setState({ landed: [roll] }));
    wait(GRACE);
    act(() => useDiceGate.setState({ relic: false }));
    wait(GRACE);
    expect(notice()).toBe("Ola played Direct HitOla: Direct Hit - rolled 7");
    // The next one is in the queue already when a scene starts.
    setFeed([played(1), played(2), played(3, "sabo1")]);
    view.rerender(area());
    wait(GRACE);
    act(() => useDiceGate.setState({ relic: true }));
    wait(6000);
    expect(notice()).toBeNull();
    act(() => useDiceGate.setState({ relic: false }));
    expect(notice()).toBe("Ola played Sabotage");
  });

  it("a long scene with many plays: afterwards the newest, with the right number", () => {
    const view = render(area());
    act(() => useDiceGate.setState({ relic: true }));
    const entries = [played(1)];
    for (let seq = 2; seq <= 31; seq += 1) {
      entries.push(played(seq, seq === 31 ? "sabo1" : "dh1"));
      // The server's feed is a window too: only its newest entries are there at the end.
      setFeed(entries.slice(-10));
      view.rerender(area());
    }
    act(() => useDiceGate.setState({ relic: false }));
    wait(GRACE);
    expect(notice()).toBe("Ola played Sabotage+29 in Activity");
  });

  it("how a reaction window ended: only a new result, none after a reload", () => {
    const result = (seq: number): WindowResultData => ({
      seq, kind: "sabotage", label: null, cardId: "dh1", playedBy: ["p2"], cancelled: true,
    });
    game.result = result(5);
    const view = render(area());
    wait(GRACE);
    expect(notice()).toBeNull();
    game.result = result(6);
    view.rerender(area());
    wait(GRACE);
    expect(notice()).toMatch(/cancelled Direct Hit\.$/);
  });

  it("a refusal the open window already shows is not repeated", () => {
    render(area());
    setInlineRefusal("Too late.");
    act(() => useAppStore.getState().setNotice("Too late.", "error"));
    expect(notice()).toBeNull();
    act(() => setInlineRefusal(null));
    expect(notice()).toBeNull();
  });

  it("a play that came back tells only its owner why, with the card's name", () => {
    const seats = (id: string, ...reasons: string[]) => [
      { discordId: id, reactionPrefs: { notices: reasons.map((reason) => ({ category: "all", actor: id, reason })) } satisfies Prefs },
    ];
    game.players = [...seats("p1"), ...seats("p2")];
    const view = render(area());
    game.players = [...seats("p1", "Your queued play of dh1 returned to your hand - the window closed."), ...seats("p2")];
    view.rerender(area());
    expect(notice()).toBe("Your queued play of Direct Hit returned to your hand - the window closed.");
    wait(5100);
    // Taking it back is the player's own click, and another seat's message is never read.
    game.players = [
      ...seats("p1", "Your queued play of dh1 returned to your hand - the window closed.", "Your queued play of dh1 returned to your hand - you took it back."),
      ...seats("p2", "Your queued play of sabo1 returned to your hand - the window closed."),
    ];
    view.rerender(area());
    wait(100);
    expect(notice()).toBeNull();
  });
});
