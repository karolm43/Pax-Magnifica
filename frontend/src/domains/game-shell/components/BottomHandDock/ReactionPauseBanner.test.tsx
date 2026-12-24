import { act, fireEvent, render, screen } from "@testing-library/react";
import { StrictMode } from "react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type {
  PendingWindow,
  QueuedPlayData,
  ReactionPauseData,
  WindowResultData,
} from "@/entities/data/types";
import { useAppStore } from "@/state/appStore";
import { ReactionPauseBanner } from "./ReactionPauseBanner";

const pauseRef: { current: ReactionPauseData | null } = { current: null };
const resultRef: { current: WindowResultData | null } = { current: null };
const heldRef: { current: { cardId: string } | null } = { current: null };
const queuedRef: { current: QueuedPlayData[] } = { current: [] };
const windowRef: { current: PendingWindow | null } = { current: null };
const offersRef: { current: { id: string; playerId: string; mandatory: boolean; label: string }[] } = {
  current: [],
};
const post = vi.fn<(action: string, actor: string) => void>();

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({
    data: {
      reactionPause: pauseRef.current,
      heldPlay: heldRef.current,
      queuedPlays: queuedRef.current,
      pendingWindow: windowRef.current,
      pendingOffers: offersRef.current,
      lastWindowResult: resultRef.current,
    },
  }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useActivityFeed: () => ({
    data: {
      entries: [
        {
          seq: 1,
          is_current: true,
          created_at: null,
          activity: {
            kind: "turn",
            action: "round.start",
            actor_id: null,
            target_id: null,
            subject: "1",
            detail: null,
            round: 1,
            phase: "action",
            facts: [],
          },
        },
      ],
      players: {},
      current_seq: null,
    },
  }),
}));
vi.mock("../ActivityPanel/useActivityContext", () => ({
  useActivityContext: () => ({
    players: {},
    systemName: (pos: string) => pos,
    systemHint: () => "",
  }),
}));
vi.mock("@/api/useActionCard", () => ({
  postReactionPause: (action: string, actor: string) => {
    post(action, actor);
  },
}));
vi.mock("@/shared/ui/PlayerTag", () => ({
  PlayerTag: ({ playerId }: { playerId: string }) => <span>{playerId}</span>,
}));

const pause = (over: Partial<ReactionPauseData> = {}): ReactionPauseData => ({
  key: "3|agenda.revealed|after|{}",
  label: "After an agenda is revealed",
  event: "agenda.revealed",
  moment: "after",
  subject: null,
  subjectColor: null,
  openedAt: 100,
  pauseSeconds: 10,
  eligible: ["p1", "p3"],
  passed: [],
  ...over,
});

const banner = (viewer: string | null, onNeedHand = vi.fn(), playing = false) => (
  <MemoryRouter>
    <ReactionPauseBanner viewerId={viewer} onNeedHand={onNeedHand} playing={playing} />
  </MemoryRouter>
);
const show = (viewer: string | null, onNeedHand = vi.fn()) => render(banner(viewer, onNeedHand));
const sent = (action: string) => post.mock.calls.filter(([a]) => a === action).length;

describe("ReactionPauseBanner (RULES.md 54.10–54.11)", () => {
  beforeEach(() => {
    post.mockReset();
    heldRef.current = null;
    pauseRef.current = null;
    queuedRef.current = [];
    windowRef.current = null;
    offersRef.current = [];
    resultRef.current = null;
  });

  it("bez pauzy nic nie pokazuje", () => {
    show("p1");
    expect(screen.queryByRole("status", { name: "Reaction window" })).toBeNull();
  });

  it("'What just happened' (T-0886): the important list is open in the banner, no toggle", () => {
    pauseRef.current = pause();
    show("p1");
    expect(screen.queryByRole("button", { name: "What just happened" })).toBeNull();
    expect(screen.getByRole("list", { name: "Recent activity" })).toBeTruthy();
    expect(screen.getByText("Round 1 begins")).toBeTruthy();
  });

  it("the window story, pass line and own playable texts are visible (T-0886)", () => {
    pauseRef.current = pause({
      facts: {
        actor: "p2",
        target: null,
        attacker: null,
        defender: null,
        system: "18",
        planet: null,
        units: [],
        hits: null,
        hitsBy: {},
        hitsLeft: null,
        card: "law_x",
        kind: null,
      },
    });
    render(banner("p1"));
    expect(screen.getByText("p2 revealed law_x.")).toBeTruthy();
    expect(
      screen.getByText("If you pass: voting starts with the revealed agenda."),
    ).toBeTruthy();
  });

  it("the first pause result after mounting with none fires; a lower seq is silent (T-0886)", () => {
    useAppStore.setState({ notice: null });
    pauseRef.current = pause();
    const view = show("p1"); // mounts with NO result
    resultRef.current = {
      seq: 3,
      kind: "pause",
      label: "After an agenda is revealed",
      cardId: null,
      playedBy: [],
      cancelled: null,
    };
    view.rerender(banner("p1"));
    expect(useAppStore.getState().notice).toEqual({
      text: "Nobody reacted (After an agenda is revealed).",
      kind: "info",
      ttlMs: 4000,
    });
    const fired = useAppStore.getState().notice;
    resultRef.current = { ...resultRef.current, seq: 2 }; // Undo rewind
    view.rerender(banner("p1"));
    expect(useAppStore.getState().notice).toBe(fired);
    resultRef.current = { ...resultRef.current, seq: 4, playedBy: ["p3"] };
    view.rerender(banner("p1"));
    expect(useAppStore.getState().notice).toEqual({
      text: "p3 made a play in the reaction window.",
      kind: "info",
      ttlMs: 4000,
    });
  });

  it("pytany gracz widzi okno, najdłuższy czas i Pass; ręka się rozwija", () => {
    pauseRef.current = pause();
    const onNeedHand = vi.fn();
    show("p1", onNeedHand);
    expect(screen.getByRole("status", { name: "Reaction window" })).toHaveTextContent(
      "After an agenda is revealed",
    );
    expect(screen.getByText("up to 10 s")).toBeTruthy();
    expect(onNeedHand).toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    expect(post).toHaveBeenCalledWith("pass", "p1");
    fireEvent.click(screen.getByRole("button", { name: "+10s" }));
    expect(post).toHaveBeenCalledWith("wait", "p1");
  });

  it("gracz spoza pytanych tylko czeka i nie widzi, ilu spasowało", () => {
    pauseRef.current = pause({ passed: [], extensions: 1 });
    show("p2");
    expect(screen.queryByRole("button", { name: "Pass" })).toBeNull();
    expect(screen.queryByRole("button", { name: "+10s" })).toBeNull();
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("Waiting for reactions");
    expect(banner).toHaveTextContent("Someone asked for more time");
    expect(banner).not.toHaveTextContent("passed");
    // Neutral waiting surface (T-0334): no eligible player is listed as still to act.
    expect(banner).not.toHaveTextContent("p1");
    expect(banner).not.toHaveTextContent("p3");
    expect(screen.getByText("up to 10 s")).toBeTruthy();
  });

  it("gracz, który spasował: bez Pass i bez rozwijania ręki, ale z More time i bez mechanizmu w tekście", () => {
    pauseRef.current = pause({ passed: ["p3"], answered: ["p3"] });
    const onNeedHand = vi.fn();
    show("p3", onNeedHand);
    expect(onNeedHand).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Pass" })).toBeNull();
    expect(screen.getByRole("button", { name: "+10s" })).toBeEnabled();
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("You've passed");
    expect(banner).not.toHaveTextContent("no card in your hand");
    expect(banner).not.toHaveTextContent("engine passes for you");
    expect(screen.getByText("up to 10 s")).toBeTruthy();
  });

  it("gracz, za którego spasował silnik: ręka się nie rozwija, ale może kliknąć Pass", () => {
    pauseRef.current = pause({ passed: ["p3"], answered: [] });
    const onNeedHand = vi.fn();
    show("p3", onNeedHand);
    expect(onNeedHand).not.toHaveBeenCalled();
    expect(screen.getByRole("status", { name: "Reaction window" })).toHaveTextContent(
      "The game has passed for you",
    );
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    expect(post).toHaveBeenCalledWith("pass", "p3");
  });

  it("solo: no time limit, no clock and no More time", () => {
    pauseRef.current = pause({ pauseSeconds: null });
    show("p1");
    expect(screen.queryByText(/up to/)).toBeNull();
    expect(screen.queryByRole("button", { name: "+10s" })).toBeNull();
    expect(screen.getByRole("button", { name: "Pass" })).toBeTruthy();
  });

  it("asks the server once a second whether the window is over, also in StrictMode", () => {
    vi.useFakeTimers();
    try {
      pauseRef.current = pause();
      const view = render(<StrictMode>{banner("p1")}</StrictMode>);
      expect(sent("release")).toBe(0);
      act(() => void vi.advanceTimersByTime(3000));
      expect(sent("release")).toBe(3);
      // Alone against bots the window waits for the viewer: nothing to ask until they pass.
      post.mockReset();
      pauseRef.current = pause({ pauseSeconds: null });
      view.rerender(<StrictMode>{banner("p1")}</StrictMode>);
      act(() => void vi.advanceTimersByTime(3000));
      expect(sent("release")).toBe(0);
    } finally {
      vi.useRealTimers();
    }
  });

  it("picking up a card asks for more time by itself, once per window", () => {
    pauseRef.current = pause();
    const view = render(<StrictMode>{banner("p1")}</StrictMode>);
    const pickUp = (playing: boolean) =>
      view.rerender(<StrictMode>{banner("p1", vi.fn(), playing)}</StrictMode>);
    expect(sent("wait")).toBe(0);
    pickUp(true);
    pickUp(false);
    pickUp(true);
    expect(sent("wait")).toBe(1);
    pickUp(false);
    pauseRef.current = pause({ openedAt: 200 }); // the same window opens again
    pickUp(true);
    expect(sent("wait")).toBe(2);
  });

  it("while a Sabotage hold is open the pause more-time is not asked (it would 422), then it is", () => {
    pauseRef.current = pause();
    heldRef.current = { cardId: "sabo1" };
    const view = render(banner("p1", vi.fn(), true));
    expect(sent("wait")).toBe(0);
    heldRef.current = null; // the hold is over; the player is still playing their card
    view.rerender(banner("p1", vi.fn(), true));
    expect(sent("wait")).toBe(1);
  });

  it("no release probe while a Sabotage hold is open (the route is gated); probes resume after", () => {
    vi.useFakeTimers();
    try {
      pauseRef.current = pause();
      heldRef.current = { cardId: "sabo1" };
      const view = render(banner("p2"));
      act(() => void vi.advanceTimersByTime(3000));
      expect(sent("release")).toBe(0);
      heldRef.current = null;
      view.rerender(banner("p2"));
      act(() => void vi.advanceTimersByTime(2000));
      expect(sent("release")).toBe(2);
    } finally {
      vi.useRealTimers();
    }
  });

  it("does not ask for more time in solo, for a player who is not asked, or a second time", () => {
    for (const [viewer, over] of [
      ["p1", { pauseSeconds: null }],
      ["p2", {}],
      ["p1", { askedForTime: ["p1"] }],
    ] as const) {
      pauseRef.current = pause(over as Partial<ReactionPauseData>);
      render(banner(viewer, vi.fn(), true)).unmount();
    }
    expect(sent("wait")).toBe(0);
  });

  it("More time raz na okno", () => {
    pauseRef.current = pause({ askedForTime: ["p1"], pauseSeconds: 14, extensions: 1 });
    show("p1");
    expect(screen.getByRole("button", { name: "+10s" })).toBeDisabled();
    expect(screen.getByText("up to 14 s")).toBeTruthy();
  });

  it("pauza karty strategii: kto zagrał, jaka karta i obie zdolności", () => {
    pauseRef.current = pause({
      event: "strategy.action",
      label: "Ends with the first choice of the primary ability",
      subject: "p1",
      strategyCard: 1,
      playedBy: "p1",
    });
    show("p2");
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("p1");
    expect(banner).toHaveTextContent("played");
    expect(banner).toHaveTextContent("Leadership");
    expect(banner).toHaveTextContent("Primary:");
    expect(banner).toHaveTextContent("Gain 3 command tokens");
    // Another player may follow the secondary ability; the owner may not.
    expect(banner).toHaveTextContent("Secondary — you may follow:");
  });

  it("pauza secondary karty strategii: follower podąża za właścicielem, nie „played” (T-0484)", () => {
    pauseRef.current = pause({
      event: "strategy.action",
      label: "When a strategic action would be performed",
      subject: "p2",
      strategyCard: 1,
      playedBy: "p2",
      strategyAbility: "secondary",
      cardOwnerId: "p1",
    });
    show("p1");
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("p2");
    expect(banner).toHaveTextContent("follows");
    expect(banner).toHaveTextContent("p1");
    expect(banner).toHaveTextContent("Leadership");
    expect(banner).not.toHaveTextContent("played");
  });

  it("primary pauzy strategii: właściciel zagrał kartę, nie „podąża” za sobą (typed strategyAbility)", () => {
    pauseRef.current = pause({
      event: "strategy.action",
      label: "When a strategic action would be performed",
      subject: "p1",
      strategyCard: 1,
      playedBy: "p1",
      strategyAbility: "primary",
      cardOwnerId: "p1",
    });
    show("p2");
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("played");
    expect(banner).not.toHaveTextContent("follows");
  });

  it("queued play (54.17): the viewer who queued sees the queued line instead of the react prompt", () => {
    pauseRef.current = pause({ passed: ["p1"] });
    queuedRef.current = [{ kind: "action_card", id: "sabo1", name: "Sabotage" }];
    show("p1");
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent(
      "Your card is queued - cards resolve in turn order after this pause.",
    );
    expect(banner).not.toHaveTextContent("You can react");
  });

  it("no queued play: no queued line (others see nothing - backend sends them an empty queue)", () => {
    pauseRef.current = pause();
    queuedRef.current = [];
    show("p2");
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).not.toHaveTextContent("queued");
    expect(banner).toHaveTextContent("Waiting for reactions");
  });

  it("właściciel karty strategii nie widzi „you may follow”", () => {
    pauseRef.current = pause({
      event: "strategy.action",
      subject: "p1",
      strategyCard: 1,
      playedBy: "p1",
    });
    show("p1");
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("Secondary:");
    expect(banner).not.toHaveTextContent("you may follow");
  });
});

const reactionWindow = (over: Partial<PendingWindow> = {}): PendingWindow => ({
  windowType: "REACTION",
  currentResponder: "red",
  currentResponderId: "p1",
  queue: ["red"],
  cursor: 0,
  remaining: 1,
  responded: [],
  context: { event: "player.passed", moment: "when" },
  isComplete: false,
  ...over,
});

describe("ReactionPauseBanner — REACTION pendingWindow without a pause (T-0707)", () => {
  beforeEach(() => {
    post.mockReset();
    pauseRef.current = null;
    queuedRef.current = [];
    windowRef.current = null;
    offersRef.current = [];
  });

  // One moment, one window (T-0867): the offer stands in the Decisions column with its own
  // "Don't use" (OfferNeverAsk.test.tsx covers its decline), so no second window repeats it.
  it.each([false, true])("controlled seat with its own offer (mandatory: %s): no second window", (mandatory) => {
    windowRef.current = reactionWindow();
    offersRef.current = [{ id: "of3", playerId: "p1", mandatory, label: "Hyperion" }];
    show("p1");
    expect(screen.queryByRole("status", { name: "Reaction window" })).toBeNull();
  });

  it("controlled seat without an offer in the column: the window says where to decide, with no Pass", () => {
    windowRef.current = reactionWindow();
    show("p1");
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("Player passed");
    expect(banner).toHaveTextContent("Decide on your pending reaction in the Decisions panel");
    expect(screen.queryByRole("button", { name: "Pass" })).toBeNull();
  });

  it("another seat: the window is visible as a neutral wait with no Pass", () => {
    windowRef.current = reactionWindow();
    offersRef.current = [{ id: "of3", playerId: "p1", mandatory: false, label: "Hyperion" }];
    show("p2");
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("Waiting for reactions");
    expect(screen.queryByRole("button", { name: "Pass" })).toBeNull();
  });

  it("a completed window shows nothing", () => {
    windowRef.current = reactionWindow({ isComplete: true });
    show("p1");
    expect(screen.queryByRole("status", { name: "Reaction window" })).toBeNull();
  });
});
