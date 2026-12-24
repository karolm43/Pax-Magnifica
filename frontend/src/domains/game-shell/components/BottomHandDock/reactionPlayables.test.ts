import { createElement as h } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ActionCardPlayability } from "@/api/useActionCard";
import type { PromissoryPlayability } from "@/api/useFactionComponents";
import type { HeldPlayData, ReactionPauseData } from "@/entities/data/types";
import {
  bannerCoversPlayer,
  clearDismissedReactionKeys,
  dismissedReactionKeysFor,
  pruneDismissedReactionKeys,
  reactionBannerDeciding,
  reactionPlayables,
  type ReactionComponent,
} from "./reactionPlayables";
import { ReactionPauseBanner } from "./ReactionPauseBanner";
import { HeldPlayBanner } from "./HeldPlayBanner";
import { readyReactions } from "./reactionReady";
import { HandReactionRows } from "@/domains/offers/HandReactionPrompts";

/*
 * No JSX in this file (`.ts`): elements are built with `createElement`. The pure-helper
 * cases pin what may be offered; the render cases pin that the banners show it, that a
 * click runs the same opener as a hand drop, and that the DecisionFrame prompt is not
 * duplicated while a banner decides for the same player (T-0423).
 */

const gameStateRef: {
  current: {
    reactionPause: ReactionPauseData | null;
    heldPlay: HeldPlayData | null;
    queuedPlays: { kind: string; id: string; name: string }[];
    activeCombat?: null;
  };
} = { current: { reactionPause: null, heldPlay: null, queuedPlays: [] } };
const actionsRef: { current: Record<string, ActionCardPlayability> | undefined } = { current: undefined };
const notesRef: { current: Record<string, PromissoryPlayability> | undefined } = { current: undefined };
const handRef: { current: { actionCards: string[]; promissoryNotes: string[] } } = {
  current: { actionCards: [], promissoryNotes: [] },
};
const postPause = vi.fn<(action: string, actor: string) => void>();
const postHeldMock = vi.fn<(action: string, actor: string) => void>();
const deskRef: { current: { discordId: string } | undefined } = { current: { discordId: "p1" } };

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: gameStateRef.current }),
}));
vi.mock("@/api/useActionCard", () => ({
  postReactionPause: (action: string, actor: string) => postPause(action, actor),
  postHeld: (action: string, actor: string) => postHeldMock(action, actor),
  postReactionPrefs: () => Promise.resolve(),
  useActionCardPlayability: () => ({ data: actionsRef.current }),
}));
vi.mock("@/api/useFactionComponents", () => ({
  usePromissoryPlayability: () => ({ data: notesRef.current }),
}));
vi.mock("@/domains/game-shell/components/SecretHand/usePlayerHand", () => ({
  usePlayerHand: () => ({ data: handRef.current }),
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => deskRef.current,
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ playerData: [] }),
}));
vi.mock("@/hooks/useFactionColors", () => ({
  useFactionColors: () => ({}),
}));
vi.mock("@/shared/ui/PlayerTag", () => ({
  PlayerTag: ({ playerId }: { playerId: string }) => h("span", null, playerId),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useActivityFeed: () => ({ data: { entries: [], players: {}, current_seq: null } }),
}));
vi.mock("@/domains/game-shell/components/ActivityPanel/useActivityContext", () => ({
  useActivityContext: () => ({
    players: {},
    systemName: (pos: string) => pos,
    systemHint: () => "",
  }),
}));
vi.mock("@/shared/ui/DecisionFrame", () => ({
  DecisionFrame: ({
    title,
    useLabel,
    onUse,
    skipLabel,
    onSkip,
  }: {
    title: string;
    useLabel?: string;
    onUse?: () => void;
    skipLabel?: string;
    onSkip?: () => void;
  }) =>
    h(
      "div",
      null,
      h("span", null, title),
      useLabel ? h("button", { type: "button", onClick: onUse }, useLabel) : null,
      skipLabel ? h("button", { type: "button", onClick: onSkip }, skipLabel) : null,
    ),
}));

const card = (
  card_id: string,
  playable: boolean,
  reaction: boolean,
  holdSeq?: number | null,
): ActionCardPlayability => ({
  card_id,
  playable,
  reaction,
  reason: null,
  implemented: true,
  ...(holdSeq != null ? { hold_seq: holdSeq } : null),
});
const note = (note_id: string, playable: boolean, reaction: boolean): PromissoryPlayability => ({
  note_id,
  template: note_id,
  owner_id: "p2",
  playable,
  reaction,
  reason: null,
  implemented: true,
});
const component = (over: Partial<ReactionComponent> = {}): ReactionComponent => ({
  player_id: "p1",
  kind: "leader",
  component_id: "berekar",
  name: "Berekar Berekon",
  text: "",
  ...over,
});

const NAMES: Record<string, string> = { upgrade1: "Upgrade", sabo1: "Sabotage", note1: "Trade Accord" };
const build = (over: Partial<Parameters<typeof reactionPlayables>[0]> = {}) => {
  const onPlayCard = vi.fn<(tab: "actions" | "notes", id: string) => void>();
  const onUseComponent = vi.fn<(c: ReactionComponent) => void>();
  const rows = reactionPlayables({
    viewerId: "p1",
    nameOfCard: (id) => NAMES[id],
    nameOfNote: (id) => NAMES[id],
    onPlayCard,
    onUseComponent,
    ...over,
  });
  return { rows, onPlayCard, onUseComponent };
};

const pauseFixture = (over: Partial<ReactionPauseData> = {}): ReactionPauseData => ({
  key: "3|agenda.revealed|after|{}",
  label: "After an agenda is revealed",
  event: "agenda.revealed",
  subject: null,
  subjectColor: null,
  openedAt: 100,
  pauseSeconds: 10,
  eligible: ["p1"],
  passed: [],
  ...over,
});
const heldFixture = (over: Partial<HeldPlayData> = {}): HeldPlayData => ({
  playerId: "p1",
  cardId: "ec1",
  cardName: "Experimental Bombardment",
  text: "Play immediately after another player's model is declared.",
  openedAt: 100,
  holdSeconds: 10,
  eligible: ["p2"],
  passed: [],
  ...over,
});

const upgradeRows = () =>
  build({ viewerId: "p1", actions: { upgrade1: card("upgrade1", true, true) } });

describe("reactionPlayables catalogue texts (T-0886)", () => {
  it("rows carry the full text of the card, the note and the component", () => {
    const { rows } = build({
      actions: { sabo1: card("sabo1", true, true) },
      notes: { note1: note("note1", true, true) },
      components: [component({ text: "Use Berekar." })],
      textOfCard: (id) => `Card text ${id}`,
      textOfNote: (id) => `Note text ${id}`,
    });
    expect(rows.map((r) => [r.name, r.text])).toEqual([
      ["Sabotage", "Card text sabo1"],
      ["Trade Accord", "Note text note1"],
      ["Berekar Berekon", "Use Berekar."],
    ]);
  });
});

describe("reactionPlayables (T-0423)", () => {
  it("merges a ready card, a ready note and an own component into labelled rows", () => {
    const { rows } = build({
      actions: { upgrade1: card("upgrade1", true, true) },
      notes: { note1: note("note1", true, true) },
      components: [component()],
    });
    expect(rows.map((r) => [r.key, r.label, r.kind])).toEqual([
      ["actions:upgrade1", "Play Upgrade", "card"],
      ["notes:note1", "Play Trade Accord", "note"],
      ["component:leader:berekar", "Use Berekar Berekon", "component"],
    ]);
  });

  it("a card row runs the same opener as a hand drop; a component row opens its modal", () => {
    const { rows, onPlayCard, onUseComponent } = build({
      actions: { sabo1: card("sabo1", true, true) },
      components: [component()],
    });
    rows[0].onPlay();
    expect(onPlayCard).toHaveBeenCalledWith("actions", "sabo1");
    rows[1].onPlay();
    expect(onUseComponent).toHaveBeenCalledWith(component());
  });

  it("excludes unplayable and non-reaction cards, muted cards and other players' components", () => {
    const { rows } = build({
      actions: {
        upgrade1: card("upgrade1", false, true),
        sabo1: card("sabo1", true, false),
      },
      notes: { note1: note("note1", true, true) },
      mutedCards: ["Trade Accord"],
      components: [component({ player_id: "p2", component_id: "theirs", name: "Theirs" })],
    });
    expect(rows).toEqual([]);
  });

  it("no viewer, no rows (never offer from an unknown seat)", () => {
    const { rows } = build({ viewerId: null, actions: { upgrade1: card("upgrade1", true, true) } });
    expect(rows).toEqual([]);
  });

  it("duplicate copies of one card collapse to a single button", () => {
    const { rows } = build({
      actions: { a: card("sabo1", true, true), b: card("sabo1", true, true) },
    });
    expect(rows.map((r) => r.label)).toEqual(["Play Sabotage"]);
  });
});

describe("readyReactions carry the hold-rewind seq (T-0873)", () => {
  it("a just-passed card keeps its hold_seq; an open-window card has no seq", () => {
    const rows = readyReactions(
      {
        blitz1: card("blitz1", true, true, 41),
        zero1: card("zero1", true, true, 0),
        sabo1: card("sabo1", true, true),
        noteCard: card("note1", false, true, 9),
      },
      { note1: note("note1", true, true) },
    );
    expect(rows).toEqual([
      { tab: "actions", id: "blitz1", seq: 41 },
      { tab: "actions", id: "zero1", seq: 0 },
      { tab: "actions", id: "sabo1" },
      { tab: "notes", id: "note1" },
    ]);
  });
});

describe("reactionBannerDeciding (T-0423)", () => {
  const state = (
    over: Partial<Parameters<typeof reactionBannerDeciding>[0]> = {},
  ): Parameters<typeof reactionBannerDeciding>[0] => ({
    reactionPause: { eligible: ["p1"], passed: [] },
    heldPlay: null,
    queuedPlays: [],
    ...over,
  });

  it("pause deciding for the viewer is true; passed or queued is false", () => {
    expect(reactionBannerDeciding(state(), "p1")).toBe(true);
    expect(reactionBannerDeciding(state({ reactionPause: { eligible: ["p1"], passed: ["p1"] } }), "p1")).toBe(false);
    expect(reactionBannerDeciding(state({ queuedPlays: [{ kind: "action_card" }] }), "p1")).toBe(false);
    expect(reactionBannerDeciding(state(), "p2")).toBe(false);
  });

  it("a Sabotage hold deciding for the viewer is true; passed is false", () => {
    const held = state({ reactionPause: null, heldPlay: { eligible: ["p2"], passed: [] } });
    expect(reactionBannerDeciding(held, "p2")).toBe(true);
    expect(reactionBannerDeciding(held, "p1")).toBe(false);
    expect(
      reactionBannerDeciding(
        state({ reactionPause: null, heldPlay: { eligible: ["p2"], passed: ["p2"] } }),
        "p2",
      ),
    ).toBe(false);
  });

  it("no state, no banner", () => {
    expect(reactionBannerDeciding(null, "p1")).toBe(false);
    expect(reactionBannerDeciding(undefined, "p1")).toBe(false);
  });
});

describe("bannerCoversPlayer (attempt 2: only the desk player's banner is on this screen)", () => {
  const state = {
    reactionPause: { eligible: ["p1", "p2"], passed: [] },
    heldPlay: null,
    queuedPlays: [],
  };

  it("the desk player deciding in the window is covered", () => {
    expect(bannerCoversPlayer(state, "p1", "p1")).toBe(true);
  });

  it("another hand owner deciding in the same window is NOT covered (their frames stay)", () => {
    expect(bannerCoversPlayer(state, "p1", "p2")).toBe(false);
  });

  it("no desk player, nobody is covered", () => {
    expect(bannerCoversPlayer(state, null, "p1")).toBe(false);
    expect(bannerCoversPlayer(state, undefined, "p1")).toBe(false);
  });

  it("a dismissed card is excluded from banner rows by its hand-prompt key", () => {
    const { rows } = build({
      actions: { upgrade1: card("upgrade1", true, true) },
      dismissedKeys: ["actions:Upgrade"],
    });
    expect(rows).toEqual([]);
  });
});

describe("banners show named play buttons (T-0423)", () => {
  beforeEach(() => {
    postPause.mockReset();
    postHeldMock.mockReset();
    clearDismissedReactionKeys();
    deskRef.current = { discordId: "p1" };
    gameStateRef.current = { reactionPause: null, heldPlay: null, queuedPlays: [] };
    actionsRef.current = undefined;
    notesRef.current = undefined;
    handRef.current = { actionCards: [], promissoryNotes: [] };
  });

  it("pause banner names the playable card next to Pass; clicking it opens the play path", () => {
    gameStateRef.current.reactionPause = pauseFixture();
    const { rows, onPlayCard } = upgradeRows();
    render(
      h(MemoryRouter, null, h(ReactionPauseBanner, { viewerId: "p1", onNeedHand: vi.fn(), playables: rows })),
    );
    const banner = screen.getByRole("status", { name: "Reaction window" });
    expect(banner).toHaveTextContent("You can play: Upgrade");
    fireEvent.click(screen.getByRole("button", { name: "Play Upgrade" }));
    // Same opener the hand drop uses in BottomHandDock (`setPlayingCard`).
    expect(onPlayCard).toHaveBeenCalledWith("actions", "upgrade1");
    expect(screen.getByRole("button", { name: "Pass" })).toBeTruthy();
  });

  it("an unplayable card gets no button and the banner copy is unchanged", () => {
    gameStateRef.current.reactionPause = pauseFixture();
    const { rows } = build({ viewerId: "p1", actions: { upgrade1: card("upgrade1", false, true) } });
    render(
      h(MemoryRouter, null, h(ReactionPauseBanner, { viewerId: "p1", onNeedHand: vi.fn(), playables: rows })),
    );
    expect(screen.queryByRole("button", { name: /^Play / })).toBeNull();
    expect(screen.getByRole("status", { name: "Reaction window" })).toHaveTextContent(
      "You can react: play a card from your hand now, or pass.",
    );
  });

  it("after a queued play the play buttons are gone", () => {
    gameStateRef.current.reactionPause = pauseFixture();
    gameStateRef.current.queuedPlays = [{ kind: "action_card", id: "upgrade1", name: "Upgrade" }];
    const { rows } = upgradeRows();
    render(
      h(MemoryRouter, null, h(ReactionPauseBanner, { viewerId: "p1", onNeedHand: vi.fn(), playables: rows })),
    );
    expect(screen.queryByRole("button", { name: "Play Upgrade" })).toBeNull();
    expect(screen.getByRole("status", { name: "Reaction window" })).toHaveTextContent("Your card is queued");
  });

  it("another seat never sees play buttons or card names in the banner", () => {
    gameStateRef.current.reactionPause = pauseFixture();
    const { rows } = upgradeRows();
    render(
      h(MemoryRouter, null, h(ReactionPauseBanner, { viewerId: "p2", onNeedHand: vi.fn(), playables: rows })),
    );
    expect(screen.queryByRole("button", { name: "Play Upgrade" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Pass" })).toBeNull();
    expect(screen.getByRole("status", { name: "Reaction window" })).not.toHaveTextContent("Upgrade");
  });

  it("Sabotage hold shows Play Sabotage next to Pass and runs the play opener", () => {
    gameStateRef.current.heldPlay = heldFixture();
    const { rows, onPlayCard } = build({
      viewerId: "p2",
      actions: { sabo1: card("sabo1", true, true) },
    });
    render(
      h(MemoryRouter, null, h(HeldPlayBanner, { viewerId: "p2", onNeedHand: vi.fn(), playables: rows })),
    );
    const banner = screen.getByRole("status", { name: "Sabotage window" });
    expect(banner).toHaveTextContent("You can play: Sabotage");
    fireEvent.click(screen.getByRole("button", { name: "Play Sabotage" }));
    expect(onPlayCard).toHaveBeenCalledWith("actions", "sabo1");
    expect(screen.getByRole("button", { name: "Pass" })).toBeTruthy();
  });

  it("counter Sabotage: the counter explanation stays and the plays are appended (attempt 2)", () => {
    gameStateRef.current.heldPlay = heldFixture({
      counter: { playerId: "p2", cardId: "sabo1", cardName: "Sabotage" },
    });
    const { rows } = build({ viewerId: "p2", actions: { sabo1: card("sabo1", true, true) } });
    render(
      h(MemoryRouter, null, h(HeldPlayBanner, { viewerId: "p2", onNeedHand: vi.fn(), playables: rows })),
    );
    const banner = screen.getByRole("status", { name: "Sabotage window" });
    expect(banner).toHaveTextContent("Use Instinct Training to cancel the Sabotage, or pass.");
    expect(banner).toHaveTextContent("You can play: Sabotage.");
    expect(screen.getByRole("button", { name: "Play Sabotage" })).toBeTruthy();
  });

  it("Sabotage hold without a playable Sabotage keeps the drag copy and no button", () => {
    gameStateRef.current.heldPlay = heldFixture();
    render(h(MemoryRouter, null, h(HeldPlayBanner, { viewerId: "p2", onNeedHand: vi.fn(), playables: [] })));
    expect(screen.queryByRole("button", { name: /^Play / })).toBeNull();
    expect(screen.getByRole("status", { name: "Sabotage window" })).toHaveTextContent(
      "Drag Sabotage from your hand to cancel it, or pass.",
    );
  });

  it("HandReactionPrompts does not duplicate a card the banner already names", () => {
    handRef.current = { actionCards: ["upgrade1"], promissoryNotes: [] };
    actionsRef.current = { upgrade1: card("upgrade1", true, true) };
    const onPlay = vi.fn();
    const rows = () =>
      render(h(HandReactionRows, { gameId: "g1", playerId: "p1", owner: null, onPlay }));

    // No banner deciding for p1: the DecisionFrame prompt shows as before.
    const first = rows();
    expect(screen.getByRole("button", { name: "Play upgrade1" })).toBeTruthy();
    first.unmount();

    // Pause deciding for p1: the banner owns the prompt, the frame is hidden.
    gameStateRef.current.reactionPause = pauseFixture();
    rows();
    expect(screen.queryByRole("button", { name: "Play upgrade1" })).toBeNull();
  });

  it("another hand owner keeps their frame while the desk player's banner decides (attempt 2)", () => {
    handRef.current = { actionCards: ["upgrade1"], promissoryNotes: [] };
    actionsRef.current = { upgrade1: card("upgrade1", true, true) };
    // Pause decides for BOTH p1 and p2, but the banner on this screen is the desk
    // player's (p1) only - p2's hand prompts must not be hidden by it.
    gameStateRef.current.reactionPause = pauseFixture({ eligible: ["p1", "p2"] });
    render(h(HandReactionRows, { gameId: "g1", playerId: "p2", owner: null, onPlay: vi.fn() }));
    expect(screen.getByRole("button", { name: "Play upgrade1" })).toBeTruthy();
  });

  it("playing a just-passed card from the Decisions panel sends its seq; copies keep the played copy's seq (T-0873)", () => {
    handRef.current = { actionCards: ["mb1", "mb2"], promissoryNotes: [] };
    // Two copies of Morale Boost collapse into one row; the row plays mb1, so the seq sent
    // must be mb1's (41), not mb2's (42).
    actionsRef.current = {
      mb1: card("mb1", true, true, 41),
      mb2: card("mb2", true, true, 42),
    };
    const onPlay = vi.fn();
    render(h(HandReactionRows, { gameId: "g1", playerId: "p1", owner: null, onPlay }));
    fireEvent.click(screen.getByRole("button", { name: "Play Morale Boost" }));
    expect(onPlay).toHaveBeenCalledWith({
      playerId: "p1",
      tab: "actions",
      id: "mb1",
      name: "Morale Boost",
      seq: 41,
    });
  });

  it("playing a card in an open window from the Decisions panel sends no seq (T-0873)", () => {
    handRef.current = { actionCards: ["mb1"], promissoryNotes: [] };
    actionsRef.current = { mb1: card("mb1", true, true) };
    const onPlay = vi.fn();
    render(h(HandReactionRows, { gameId: "g1", playerId: "p1", owner: null, onPlay }));
    fireEvent.click(screen.getByRole("button", { name: "Play Morale Boost" }));
    expect(onPlay).toHaveBeenCalledWith({
      playerId: "p1",
      tab: "actions",
      id: "mb1",
      name: "Morale Boost",
      seq: undefined,
    });
  });

  it("“Not now” dismissal is shared with the banner buttons for the rest of the window (attempt 2)", () => {
    handRef.current = { actionCards: ["upgrade1"], promissoryNotes: [] };
    actionsRef.current = { upgrade1: card("upgrade1", true, true) };
    const element = h(HandReactionRows, { gameId: "g1", playerId: "p1", owner: null, onPlay: vi.fn() });
    render(element);
    fireEvent.click(screen.getByRole("button", { name: "Not now" }));
    expect(screen.queryByRole("button", { name: "Play upgrade1" })).toBeNull();
    expect(dismissedReactionKeysFor("p1")).toEqual(["actions:upgrade1"]);

    // The dock feeds the same shared keys into the banner rows: no button reappears.
    const { rows } = build({
      actions: { upgrade1: card("upgrade1", true, true) },
      nameOfCard: (id) => id,
      dismissedKeys: dismissedReactionKeysFor("p1"),
    });
    expect(rows).toEqual([]);

    // Window closes (no live rows left to prune against): the store drops the dismissal,
    // so the next window prompts again. HandReactionPrompts prunes with rows+gone keys.
    pruneDismissedReactionKeys("p1", []);
    expect(dismissedReactionKeysFor("p1")).toEqual([]);
  });
});
