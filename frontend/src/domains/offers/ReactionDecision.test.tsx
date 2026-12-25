import { StrictMode } from "react";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ActionCardPlayability } from "@/api/useActionCard";
import { useDiceGate } from "@/domains/dice/diceGate";
import { clearDismissedReactionKeys, type ReactionComponent } from "@/domains/game-shell/components/BottomHandDock/reactionPlayables";
import type { HeldPlayData, PlayerData, QueuedPlayData, ReactionPauseData, WindowFactsData } from "@/entities/data/types";
import { useAppStore } from "@/state/appStore";
import { ReactionDecision, useReactionWindows } from "./ReactionDecision";

/* Reaction windows in the Decisions panel (T-0908; RULES.md 54.10-54.17). */

type State = {
  reactionPause: ReactionPauseData | null;
  heldPlay: HeldPlayData | null;
  queuedPlays: QueuedPlayData[];
};
const state: { current: State } = { current: { reactionPause: null, heldPlay: null, queuedPlays: [] } };
const actions: { current: Record<string, ActionCardPlayability> } = { current: {} };
const post = vi.hoisted(() => ({
  pause: vi.fn<(action: string, actor: string, key?: string | null) => Promise<boolean>>(),
  held: vi.fn<(action: string, actor: string, key?: string | null) => Promise<boolean>>(),
  takeBack: vi.fn<(actor: string) => Promise<string | null>>(),
}));

vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: state.current }) }));
vi.mock("@/api/useActionCard", () => ({
  postReactionPause: post.pause,
  postHeld: post.held,
  postTakeBack: post.takeBack,
  postReactionPrefs: () => Promise.resolve(),
  useActionCardPlayability: () => ({ data: actions.current }),
}));
vi.mock("@/api/useFactionComponents", () => ({ usePromissoryPlayability: () => ({ data: undefined }) }));
vi.mock("@/domains/game-shell/components/SecretHand/usePlayerHand", () => ({
  usePlayerHand: () => ({ data: { actionCards: Object.keys(actions.current), promissoryNotes: [] } }),
}));
vi.mock("@/hooks/useFactionColors", () => ({ useFactionColors: () => ({}) }));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => ({ playerData: [] }) }));
vi.mock("@/domains/game-shell/components/ActivityPanel/useActivityContext", () => ({
  useActivityContext: () => ({ players: {}, systemName: (pos: string) => pos, systemHint: () => "" }),
}));
vi.mock("@/domains/game-shell/components/ActivityPanel/RecentActivity", () => ({ RecentActivity: () => null }));
vi.mock("@/shared/ui/PlayerTag", () => ({ PlayerTag: ({ playerId }: { playerId: string }) => <span>{playerId}</span> }));

const facts = (over: Partial<WindowFactsData> = {}): WindowFactsData => ({
  actor: "p2", target: null, attacker: null, defender: null, system: null, planet: null, units: [],
  hits: null, hitsBy: {}, hitsLeft: null, card: null, kind: null, ...over,
});
const pause = (over: Partial<ReactionPauseData> = {}): ReactionPauseData => ({
  key: "3|tactical.ships_moved|after", label: "After ships move", event: "tactical.ships_moved", moment: "after",
  subject: null, subjectColor: null, openedAt: 100, pauseSeconds: 10, eligible: ["p1", "p3"], passed: [],
  facts: facts({ system: "Arinam" }), ...over,
});
const held = (over: Partial<HeldPlayData> = {}): HeldPlayData => ({
  key: "server-key", playerId: "p2", cardId: "dh1", cardName: "Direct Hit", text: "Destroy that ship.",
  openedAt: 100, holdSeconds: 10, eligible: ["p1"], passed: [], facts: facts({ card: "dh1" }), ...over,
});
const card = (id: string, over: Partial<ActionCardPlayability> = {}): ActionCardPlayability => ({
  card_id: id, playable: true, reason: null, implemented: true, reaction: true, ...over,
});
const player = (id: string) => ({ discordId: id, faction: "sol", color: "blue" }) as unknown as PlayerData;

const onPlayCard = vi.fn();
const onUseComponent = vi.fn();
const components: { current: ReactionComponent[] } = { current: [] };

function Panel({ viewer, playing }: { viewer: string | null; playing: boolean }) {
  const windows = useReactionWindows("g1", viewer, playing);
  return (
    <div data-testid="panel" data-live={windows.live}>
      {windows.live && viewer && (
        <ReactionDecision
          gameId="g1"
          viewer={player(viewer)}
          windows={windows}
          components={components.current}
          onPlayCard={onPlayCard}
          onUseComponent={onUseComponent}
        />
      )}
    </div>
  );
}
const panel = (viewer: string | null = "p1", playing = false) => (
  <StrictMode>
    <MemoryRouter>
      <Panel viewer={viewer} playing={playing} />
    </MemoryRouter>
  </StrictMode>
);
const sent = (mock: { mock: { calls: unknown[][] } }, action: string) =>
  mock.mock.calls.filter(([a]) => a === action).length;
const button = (name: string | RegExp) => screen.getByRole("button", { name });
/** A click whose request is answered before the test goes on. */
const clickAndWait = async (name: string) => {
  fireEvent.click(button(name));
  await act(async () => {
    await Promise.resolve();
  });
};
const reaction = (name = "Reaction window") => screen.getByRole("status", { name });

beforeEach(() => {
  state.current = { reactionPause: null, heldPlay: null, queuedPlays: [] };
  actions.current = {};
  for (const mock of [post.pause, post.held]) mock.mockReset().mockResolvedValue(true);
  post.takeBack.mockReset().mockResolvedValue(null);
  onPlayCard.mockReset();
  onUseComponent.mockReset();
  components.current = [];
  clearDismissedReactionKeys();
  useDiceGate.setState({ until: 0, scene: false });
  useAppStore.setState({ notice: null });
});
afterEach(() => void vi.useRealTimers());

describe("a reaction with cards to play", () => {
  beforeEach(() => {
    state.current.reactionPause = pause();
    actions.current = { dh1: card("dh1"), sabo1: card("sabo1") };
  });

  it("says without hovering what happened, the open card, the others and what a pass means", () => {
    render(panel());
    const box = reaction();
    expect(box).toHaveTextContent("p2 moved ships into Arinam.");
    expect(box).toHaveTextContent("Direct Hit");
    expect(within(box).getByRole("button", { name: "Sabotage" })).toBeVisible();
    expect(box).toHaveTextContent("If you pass: the tactical action continues.");
    expect(box).toHaveTextContent("up to 10 s");
  });

  it("Skip opens the next card and tells the server nothing; the last Skip sends exactly one Pass", () => {
    render(panel());
    fireEvent.click(button("Skip"));
    expect(button("Play Sabotage")).toBeVisible();
    expect(post.pause).not.toHaveBeenCalled();
    const skip = button("Skip");
    fireEvent.click(skip);
    fireEvent.click(skip); // a double click
    fireEvent.click(button("Pass"));
    expect(post.pause.mock.calls).toEqual([["pass", "p1"]]);
  });

  it("the cards keep their places: Skip moves only the mark (T-0909)", () => {
    render(panel());
    const cards = () =>
      within(screen.getByRole("group", { name: "Cards you can play" }))
        .getAllByRole("button")
        .map((c) => [c.textContent, c.getAttribute("aria-pressed")]);
    expect(cards()).toEqual([["Direct Hit", "true"], ["Sabotage", "false"]]);
    fireEvent.click(button("Skip"));
    expect(cards()).toEqual([["Direct Hit", "false"], ["Sabotage", "true"]]);
  });

  it("more time changes no text of the heading but the limit; its note has room from the start (T-0909)", () => {
    const view = render(panel());
    expect(screen.getByText(", extended")).not.toBeVisible();
    state.current.reactionPause = pause({ pauseSeconds: 20, extensions: 1 });
    view.rerender(panel());
    expect(screen.getByText(", extended")).toBeVisible();
    expect(reaction()).toHaveTextContent("Reaction window - up to 20 s, extended");
  });

  it("the Tab key reaches the buttons before \"Don't ask me...\", as they are drawn (T-0909)", () => {
    render(panel());
    const menu = screen.getByText("Don't ask me...");
    for (const name of ["+10s", "Pass", "Skip", "Play Direct Hit"]) {
      expect(button(name).compareDocumentPosition(menu)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    }
  });

  it("a refused Pass can be sent again", async () => {
    post.pause.mockResolvedValueOnce(false);
    render(panel());
    await clickAndWait("Pass");
    fireEvent.click(button("Pass"));
    expect(sent(post.pause, "pass")).toBe(2);
  });

  it("the name of another card opens it, also a skipped one; Play opens its form", () => {
    render(panel());
    fireEvent.click(button("Skip"));
    fireEvent.click(button("Direct Hit"));
    fireEvent.click(button("Play Direct Hit"));
    expect(onPlayCard).toHaveBeenCalledWith(expect.objectContaining({ tab: "actions", id: "dh1", name: "Direct Hit" }));
  });

  it("the window that opens again shows skipped cards and says why it is open", async () => {
    const view = render(panel());
    fireEvent.click(button("Skip"));
    state.current.reactionPause = pause({
      openedAt: 200,
      reopened: true,
      reopenedAfter: { playerId: "p3", cardId: "sabo1", kind: "action_card" },
    });
    view.rerender(panel());
    expect(await screen.findByRole("button", { name: "Play Direct Hit" })).toBeVisible();
    expect(reaction()).toHaveTextContent("p3 played Sabotage, you can react again.");
  });

  it("after an Undo of the Pass the same window asks again and can be passed again", () => {
    const view = render(panel());
    fireEvent.click(button("Pass"));
    state.current.reactionPause = pause({ passed: ["p1"], answered: ["p1"] });
    view.rerender(panel());
    state.current.reactionPause = pause();
    view.rerender(panel());
    fireEvent.click(button("Pass"));
    expect(sent(post.pause, "pass")).toBe(2);
  });

  it("Enter and Esc neither play nor pass", () => {
    render(panel());
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onPlayCard).not.toHaveBeenCalled();
    expect(post.pause).not.toHaveBeenCalled();
    expect(button("Play Direct Hit")).toBeVisible();
  });

  it("the quick passes stand in one menu", () => {
    render(panel());
    const menu = screen.getByText("Don't ask me...").closest("details")!;
    expect(within(menu).getByText(/Ask me only when it concerns me/)).toBeInTheDocument();
  });
});

describe("a player without a card, and a seat that is not asked", () => {
  it("network: a small row with what happened, Pass and more time", () => {
    state.current.reactionPause = pause({ passed: ["p1"], answered: [], extensions: 1 });
    render(panel());
    expect(reaction()).toHaveTextContent("p2 moved ships into Arinam.");
    expect(reaction()).toHaveTextContent("You have nothing to play.");
    expect(screen.getByText("Time extended.")).toBeVisible();
    fireEvent.click(button("Pass"));
    fireEvent.click(button("+10s"));
    expect(post.pause.mock.calls).toEqual([["pass", "p1"], ["wait", "p1"]]);
  });

  it("after their own Pass: no second Pass", () => {
    state.current.reactionPause = pause({ passed: ["p1"], answered: ["p1"] });
    render(panel());
    expect(reaction()).toHaveTextContent("You've passed.");
    expect(screen.queryByRole("button", { name: "Pass" })).toBeNull();
  });

  it("a seat that is not asked sees nothing, but its client still asks whether the window is over", () => {
    vi.useFakeTimers();
    state.current.reactionPause = pause();
    render(panel("p2"));
    expect(screen.getByTestId("panel")).toBeEmptyDOMElement();
    act(() => void vi.advanceTimersByTime(2000));
    expect(post.pause.mock.calls).toEqual([
      ["release", "p2", pause().key],
      ["release", "p2", pause().key],
    ]);
  });

  it("without a seat: no request at all, in nobody's name, and nothing on the screen", () => {
    vi.useFakeTimers();
    state.current.reactionPause = pause();
    const view = render(panel(null, true));
    act(() => void vi.advanceTimersByTime(3000));
    state.current = { reactionPause: null, heldPlay: held(), queuedPlays: [{ kind: "action_card", id: "dh1", name: "Direct Hit" }] };
    view.rerender(panel(null, true));
    act(() => void vi.advanceTimersByTime(3000));
    expect(post.pause).not.toHaveBeenCalled();
    expect(post.held).not.toHaveBeenCalled();
    expect(screen.getByTestId("panel")).toBeEmptyDOMElement();
    expect(screen.getByTestId("panel")).toHaveAttribute("data-live", "false");
  });

  it("solo: no limit, no more time, and nothing at all once the player has passed", () => {
    vi.useFakeTimers();
    state.current.reactionPause = pause({ pauseSeconds: null });
    const view = render(panel("p1", true));
    expect(reaction()).not.toHaveTextContent("up to");
    expect(screen.queryByRole("button", { name: "+10s" })).toBeNull();
    act(() => void vi.advanceTimersByTime(3000));
    expect(post.pause).not.toHaveBeenCalled(); // the window waits for the player
    state.current.reactionPause = pause({ pauseSeconds: null, passed: ["p1"] });
    view.rerender(panel());
    expect(screen.getByTestId("panel")).toBeEmptyDOMElement();
  });
});

describe("timers survive the move", () => {
  it("one release request a second, also in StrictMode; the Sabotage one carries the server key", () => {
    vi.useFakeTimers();
    state.current.heldPlay = held();
    render(panel());
    act(() => void vi.advanceTimersByTime(3000));
    expect(post.held.mock.calls).toEqual(Array(3).fill(["release", "p1", "server-key"]));
  });

  it("picking up a card asks for more time by itself, once per window", () => {
    state.current.reactionPause = pause();
    const view = render(panel());
    for (const playing of [true, false, true]) view.rerender(panel("p1", playing));
    expect(sent(post.pause, "wait")).toBe(1);
    state.current.reactionPause = pause({ openedAt: 200 });
    view.rerender(panel("p1", true));
    expect(sent(post.pause, "wait")).toBe(2);
  });

  it("no automatic request when it was asked already or the seat is not asked", () => {
    state.current.reactionPause = pause({ askedForTime: ["p1"] });
    render(panel("p1", true)).unmount();
    render(panel("p2", true));
    expect(sent(post.pause, "wait")).toBe(0);
  });

  it("a restored Sabotage window is a new one", () => {
    state.current.heldPlay = held();
    const view = render(panel("p1", true));
    state.current.heldPlay = held({ restores: 1 });
    view.rerender(panel("p1", true));
    expect(sent(post.held, "wait")).toBe(2);
  });
});

describe("the Sabotage window", () => {
  it("names the card on the table and offers Sabotage", () => {
    state.current.heldPlay = held();
    actions.current = { sabo1: card("sabo1") };
    render(panel());
    expect(reaction("Sabotage window")).toHaveTextContent("p2 played Direct Hit.");
    expect(button("Play Sabotage")).toBeVisible();
    fireEvent.click(button("Pass"));
    expect(post.held.mock.calls).toEqual([["pass", "p1"]]);
  });

  it("a Sabotage that waits itself asks for Instinct Training", () => {
    state.current.heldPlay = held({ counter: { playerId: "p3", cardId: "sabo1", cardName: "Sabotage" } });
    render(panel());
    expect(reaction("Sabotage window")).toHaveTextContent("Use Instinct Training to cancel the Sabotage, or pass.");
  });

  it("Instinct Training can be used from the window itself, against the card and against a Sabotage", () => {
    const it = { player_id: "p1", kind: "technology", component_id: "it", name: "Instinct Training", text: "Cancel that card." } as const;
    components.current = [it, { ...it, player_id: "p3", name: "Somebody else's" }];
    state.current.heldPlay = held();
    const view = render(panel());
    expect(screen.getAllByRole("button", { name: /^Use / }).map((b) => b.textContent?.trim())).toEqual(["Use Instinct Training"]);
    state.current.heldPlay = held({ counter: { playerId: "p3", cardId: "sabo1", cardName: "Sabotage" } });
    view.rerender(panel());
    fireEvent.click(button("Use Instinct Training"));
    expect(onUseComponent.mock.calls).toEqual([[it]]);
  });

  it("over a pause only the Sabotage window asks and sends requests", () => {
    vi.useFakeTimers();
    state.current.reactionPause = pause();
    state.current.heldPlay = held();
    const view = render(panel("p1", true));
    act(() => void vi.advanceTimersByTime(2000));
    expect(screen.queryByRole("status", { name: "Reaction window" })).toBeNull();
    expect(post.pause).not.toHaveBeenCalled();
    state.current.heldPlay = null; // the pause goes on, the player still holds the card
    view.rerender(panel("p1", true));
    act(() => void vi.advanceTimersByTime(1000));
    expect(sent(post.pause, "wait")).toBe(1);
    expect(sent(post.pause, "release")).toBe(1);
  });
});

describe("the viewer's own waiting play (54.17)", () => {
  beforeEach(() => {
    state.current.queuedPlays = [{ kind: "action_card", id: "dh1", name: "Direct Hit" }];
  });

  it("waits for its turn; the other cards say they come after it; Take back uses its own route", async () => {
    state.current.reactionPause = pause({ passed: ["p1"], answered: ["p1"] });
    actions.current = {
      sabo1: card("sabo1", { playable: false, reason: "You already have a play queued in this pause - it resolves after." }),
    };
    render(panel());
    expect(reaction("Your waiting card")).toHaveTextContent("Direct Hit waits for its turn.");
    expect(screen.getByRole("list", { name: "Your other cards" })).toHaveTextContent("Sabotage can be played after it");
    expect(screen.queryByRole("button", { name: "Keep" })).toBeNull();
    await clickAndWait("Take back");
    expect(post.takeBack.mock.calls).toEqual([["p1"]]);
    expect(post.pause).not.toHaveBeenCalled();
  });

  it("when the window opens again: why, then Keep (the pass route) or Take back", () => {
    state.current.reactionPause = pause({
      reopened: true,
      reopenedAfter: { playerId: "p3", cardId: "sabo1", kind: "action_card" },
    });
    render(panel());
    expect(reaction()).toHaveTextContent("p3 played Sabotage, you can react again.");
    expect(reaction()).toHaveTextContent("Your Direct Hit is next");
    expect(button("Take back")).toBeEnabled();
    fireEvent.click(button("Keep"));
    expect(post.pause.mock.calls).toEqual([["pass", "p1"]]);
  });

  it("can be taken back during somebody else's Sabotage window; a refusal is told", async () => {
    state.current.heldPlay = held({ eligible: ["p3"] });
    post.takeBack.mockResolvedValue("p1 has no queued play waiting to take back.");
    render(panel());
    await clickAndWait("Take back");
    expect(useAppStore.getState().notice).toEqual({ text: "p1 has no queued play waiting to take back.", kind: "error" });
    expect(button("Take back")).toBeEnabled();
  });
});

describe("dice", () => {
  it("the window says nothing about the roll until the dice have landed", () => {
    vi.useFakeTimers();
    const view = render(panel());
    act(() => useDiceGate.setState({ until: Date.now() + 2000 }));
    state.current.reactionPause = pause({
      event: "combat.roll",
      facts: facts({ attacker: "p1", defender: "p2", hitsBy: { p1: 2, p2: 0 } }),
    });
    actions.current = { dh1: card("dh1") };
    view.rerender(panel());
    expect(reaction()).toHaveTextContent("The dice are still rolling.");
    expect(reaction()).not.toHaveTextContent(/hits|Direct Hit/);
    act(() => void vi.advanceTimersByTime(2100));
    expect(reaction()).toHaveTextContent("p1: 2 hits to assign");
    expect(button("Play Direct Hit")).toBeVisible();
  });

  it("a key moment does not hold a timed reaction", () => {
    vi.useFakeTimers();
    const view = render(panel());
    act(() => useDiceGate.setState({ scene: true }));
    state.current.reactionPause = pause();
    view.rerender(panel());
    act(() => void vi.advanceTimersByTime(400));
    expect(reaction()).toHaveTextContent("p2 moved ships into Arinam.");
  });
});

describe("a strategy card pause", () => {
  it.each([
    ["primary", "p2", "p2 played Leadership"],
    ["secondary", "p3", "p2 follows p3's Leadership"],
  ] as const)("%s", (ability, owner, text) => {
    state.current.reactionPause = pause({
      event: "strategy.action", moment: "when", strategyCard: 1, playedBy: "p2", strategyAbility: ability, cardOwnerId: owner,
    });
    render(panel());
    expect(reaction()).toHaveTextContent(text);
  });
});
