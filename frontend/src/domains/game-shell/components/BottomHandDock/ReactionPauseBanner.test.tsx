import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { PendingWindow, QueuedPlayData, ReactionPauseData } from "@/entities/data/types";
import { ReactionPauseBanner } from "./ReactionPauseBanner";

const pauseRef: { current: ReactionPauseData | null } = { current: null };
const queuedRef: { current: QueuedPlayData[] } = { current: [] };
const windowRef: { current: PendingWindow | null } = { current: null };
const offersRef: { current: { id: string; playerId: string; mandatory: boolean; label: string }[] } = {
  current: [],
};
const post = vi.fn<(action: string, actor: string) => void>();
const decline = vi.fn<(actor: string, offerId: string) => Promise<void>>();

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({
    data: {
      reactionPause: pauseRef.current,
      queuedPlays: queuedRef.current,
      pendingWindow: windowRef.current,
      pendingOffers: offersRef.current,
    },
  }),
}));
vi.mock("@/api/useActionCard", () => ({
  postReactionPause: (action: string, actor: string) => {
    post(action, actor);
  },
}));
vi.mock("@/api/useOffers", () => ({
  useOfferActions: () => ({ accept: vi.fn(), decline }),
}));
vi.mock("@/shared/ui/PlayerTag", () => ({
  PlayerTag: ({ playerId }: { playerId: string }) => <span>{playerId}</span>,
}));

const pause = (over: Partial<ReactionPauseData> = {}): ReactionPauseData => ({
  key: "3|agenda.revealed|after|{}",
  label: "After an agenda is revealed",
  event: "agenda.revealed",
  subject: null,
  subjectColor: null,
  openedAt: 100,
  pauseSeconds: 10,
  eligible: ["p1", "p3"],
  passed: [],
  ...over,
});

const show = (viewer: string | null, onNeedHand = vi.fn()) =>
  render(
    <MemoryRouter>
      <ReactionPauseBanner viewerId={viewer} onNeedHand={onNeedHand} />
    </MemoryRouter>,
  );

describe("ReactionPauseBanner (RULES.md 54.10–54.11)", () => {
  beforeEach(() => {
    post.mockReset();
    decline.mockReset();
    decline.mockResolvedValue(undefined);
    pauseRef.current = null;
    queuedRef.current = [];
    windowRef.current = null;
    offersRef.current = [];
  });

  it("bez pauzy nic nie pokazuje", () => {
    show("p1");
    expect(screen.queryByRole("status", { name: "Reaction window" })).toBeNull();
  });

  it("'What just happened' (T-0424): collapsed toggle in the banner, no list until opened", () => {
    pauseRef.current = pause();
    show("p1");
    const toggle = screen.getByRole("button", { name: "What just happened" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("list", { name: "Recent activity" })).toBeNull();
  });

  it("pytany gracz widzi okno, licznik i Pass; ręka się rozwija", () => {
    pauseRef.current = pause();
    const onNeedHand = vi.fn();
    show("p1", onNeedHand);
    expect(screen.getByRole("status", { name: "Reaction window" })).toHaveTextContent(
      "After an agenda is revealed",
    );
    expect(screen.getByLabelText("Seconds left")).toHaveTextContent("10s");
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
    expect(screen.getByLabelText("Seconds left")).toHaveTextContent("10s");
  });

  it("gracz, który spasował: bez Pass i bez rozwijania ręki, ale z More time i bez mechanizmu w tekście", () => {
    pauseRef.current = pause({ passed: ["p3"] });
    const onNeedHand = vi.fn();
    show("p3", onNeedHand);
    expect(onNeedHand).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Pass" })).toBeNull();
    expect(screen.getByRole("button", { name: "+10s" })).toBeEnabled();
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("You've passed");
    expect(banner).not.toHaveTextContent("no card in your hand");
    expect(banner).not.toHaveTextContent("engine passes for you");
    expect(screen.getByLabelText("Seconds left")).toHaveTextContent("10s");
  });

  it("More time raz na okno", () => {
    pauseRef.current = pause({ askedForTime: ["p1"], pauseSeconds: 14, extensions: 1 });
    show("p1");
    expect(screen.getByRole("button", { name: "+10s" })).toBeDisabled();
    expect(screen.getByLabelText("Seconds left")).toHaveTextContent("14s");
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
    decline.mockReset();
    decline.mockResolvedValue(undefined);
    pauseRef.current = null;
    queuedRef.current = [];
    windowRef.current = null;
    offersRef.current = [];
  });

  it("controlled seat: the reaction banner shows the window and Pass declines the optional offer", async () => {
    windowRef.current = reactionWindow();
    offersRef.current = [{ id: "of3", playerId: "p1", mandatory: false, label: "Hyperion" }];
    show("p1");
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("Player passed");
    expect(banner).toHaveTextContent("p1");
    expect(banner).toHaveTextContent("Decisions panel, or pass");
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    await waitFor(() => expect(decline).toHaveBeenCalledWith("p1", "of3"));
  });

  it("another seat: the window is visible as a neutral wait with no Pass", () => {
    windowRef.current = reactionWindow();
    offersRef.current = [{ id: "of3", playerId: "p1", mandatory: false, label: "Hyperion" }];
    show("p2");
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("Waiting for reactions");
    expect(screen.queryByRole("button", { name: "Pass" })).toBeNull();
  });

  it("a mandatory offer has no Pass, but the window surface is still shown", () => {
    windowRef.current = reactionWindow();
    offersRef.current = [{ id: "of3", playerId: "p1", mandatory: true, label: "Hyperion" }];
    show("p1");
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("Decide on your pending reaction in the Decisions panel");
    expect(screen.queryByRole("button", { name: "Pass" })).toBeNull();
  });

  it("a completed window shows nothing", () => {
    windowRef.current = reactionWindow({ isComplete: true });
    show("p1");
    expect(screen.queryByRole("status", { name: "Reaction window" })).toBeNull();
  });
});
