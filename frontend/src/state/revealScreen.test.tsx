/*
 * T-0944: while a screen turns the new public objective over, its name is nowhere else on it.
 */
import { act, cleanup, render, renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode, useRef, type ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useActivityFeed, type ActivityFeed } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";
import { TURN_LIMIT_MS, dataBeforeReveal, feedBeforeReveal, useHeldReveal, useRevealScreen } from "./revealScreen";

const entry = (seq: number, action: string, round = 2) =>
  ({ seq, is_current: false, created_at: null, activity: { action, round, facts: [] } }) as unknown as ActivityFeed["entries"][number];
const feed: ActivityFeed = {
  entries: [
    entry(3, "objective.reveal", 1),
    entry(7, "scoring.finish"),
    entry(8, "objective.reveal"),
    entry(9, "scoring.redistribute"),
  ],
  players: {},
  current_seq: 9,
};
const seqs = (value: ActivityFeed | undefined) => value?.entries.map((e) => e.seq);

type Props = Parameters<typeof useHeldReveal>[1];
function Panel(props: Props) {
  const ref = useRef<HTMLDivElement>(null);
  useHeldReveal(ref, props);
  return <div ref={ref}><article /></div>;
}
const waiting: Props = { round: 2, faceDown: true, card: undefined, ready: true };
const open: Props = { round: 2, faceDown: false, card: "game:2:corner", ready: true };
const held = () => useRevealScreen.getState().held;

/** The turn of the card, as the browser reports it; jsdom has no animations of its own. */
let turn: { finished: Promise<unknown>; end: () => void; cancel: () => void } | null;
function startTurn() {
  let end!: () => void;
  let cancel!: () => void;
  const finished = new Promise<unknown>((resolve, reject) => {
    end = () => resolve(null);
    cancel = () => reject(new Error("cancelled"));
  });
  turn = { finished, end, cancel };
  return turn;
}

beforeEach(() => {
  turn = null;
  Element.prototype.getAnimations = () => (turn ? [turn as unknown as Animation] : []);
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  delete (Element.prototype as Partial<Element>).getAnimations;
});

describe("holding the name of the objective", () => {
  it("holds from the face-down card until its front is seen", async () => {
    const view = render(<StrictMode><Panel {...waiting} /></StrictMode>);
    expect(held()).toEqual({ round: 2, late: false });
    const { end } = startTurn();
    view.rerender(<StrictMode><Panel {...open} /></StrictMode>);
    expect(held()).toEqual({ round: 2, late: false });
    await act(async () => { end(); await Promise.resolve(); });
    expect(held()).toBeNull();
    expect(useRevealScreen.getState().cardOpen).toBe(true);
  });

  it("knows a page that never showed the card face down, and waits for the PAX text", () => {
    startTurn();
    const view = render(<Panel {...open} ready={false} />);
    expect(held()).toEqual({ round: 2, late: true });
    turn = null;
    view.rerender(<Panel {...open} />);
    expect(held()).toBeNull();
  });

  it.each([
    ["no animation: reduced motion or a hidden panel", (view: ReturnType<typeof render>) => { turn = null; view.rerender(<Panel {...open} />); }],
    ["Continue in the middle of the turn", (view: ReturnType<typeof render>) => { startTurn(); view.rerender(<Panel {...open} />); view.rerender(<Panel {...open} card={undefined} />); }],
    ["the panel goes away", (view: ReturnType<typeof render>) => { startTurn(); view.rerender(<Panel {...open} />); view.unmount(); }],
  ])("lets go at once - %s", (_why, go) => {
    const view = render(<Panel {...waiting} />);
    expect(held()).not.toBeNull();
    go(view);
    expect(held()).toBeNull();
  });

  it("a cancelled turn and one that never ends keep nobody waiting", async () => {
    const view = render(<Panel {...waiting} />);
    const { cancel } = startTurn();
    view.rerender(<Panel {...open} />);
    await act(async () => { cancel(); await Promise.resolve(); await Promise.resolve(); });
    expect(held()).toBeNull();
    view.unmount();

    vi.useFakeTimers();
    startTurn();
    render(<Panel {...open} />);
    expect(held()).not.toBeNull();
    act(() => { vi.advanceTimersByTime(TURN_LIMIT_MS); });
    expect(held()).toBeNull();
  });

  it("an old turn does not let go of the card that lies face down again after an Undo", async () => {
    const view = render(<Panel {...waiting} />);
    const { cancel } = startTurn();
    view.rerender(<Panel {...open} />);
    view.rerender(<Panel {...waiting} />);
    await act(async () => { cancel(); await Promise.resolve(); await Promise.resolve(); });
    expect(held()).toEqual({ round: 2, late: false });
  });
});

describe("the rest of the screen", () => {
  it("the feed ends before the reveal, so nothing after it can be missed as news", () => {
    expect(feedBeforeReveal(feed, null)).toBe(feed);
    const before = feedBeforeReveal(feed, { round: 2, late: false });
    expect(seqs(before)).toEqual([3, 7]);
    expect(before.current_seq).toBe(7);
    // Opened after the reveal: the head stays, or the old entries would come back as news.
    const late = feedBeforeReveal(feed, { round: 2, late: true });
    expect(seqs(late)).toEqual([3, 7, 9]);
    expect(late.current_seq).toBe(9);
    expect(feedBeforeReveal(feed, { round: 3, late: false })).toBe(feed);
  });

  it("every reader of the feed gets it back after the turn; without a panel nothing is held", async () => {
    const client = new QueryClient();
    client.setQueryData(["history", "activity"], feed);
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    const wrapper = ({ children }: { children: ReactNode }) => <QueryClientProvider client={client}>{children}</QueryClientProvider>;
    const { result } = renderHook(() => useActivityFeed(), { wrapper });
    expect(seqs(result.current.data)).toEqual([3, 7, 8, 9]);
    const panel = render(<Panel {...waiting} />);
    await waitFor(() => expect(seqs(result.current.data)).toEqual([3, 7]));
    panel.unmount();
    await waitFor(() => expect(seqs(result.current.data)).toEqual([3, 7, 8, 9]));
    vi.unstubAllGlobals();
  });

  it("the objective stays face down in the tables, with its stage and without its points", () => {
    const objective = (key: string) => ({ key, name: key, pointValue: 1, revealed: true, progressThreshold: 4, factionProgress: { sol: 2 } });
    const data = {
      objectives: { stage1Objectives: [objective("lead"), objective("corner")], stage2Objectives: [], customObjectives: [], allObjectives: [objective("lead"), objective("corner")] },
      playerScoreBreakdowns: { sol: { entries: [{ objectiveKey: "lead" }, { objectiveKey: "corner" }] } },
    } as unknown as GameData;
    expect(dataBeforeReveal(data, undefined)).toBe(data);
    const shown = dataBeforeReveal(data, "corner");
    expect(JSON.stringify(shown)).not.toContain("corner");
    expect(shown?.objectives?.stage1Objectives.map((o) => [o.revealed, o.pointValue])).toEqual([[true, 1], [false, 1]]);
    expect(JSON.stringify(data)).toContain("corner");
  });
});
