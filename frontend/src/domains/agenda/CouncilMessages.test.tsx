/*
 * Messages of the table while the Galactic Council is open (T-0056): the reaction banners take the
 * place of the status sentence instead of lying on the card, and a refusal of the engine is shown
 * once, by the action that caused it.
 */
import { act, fireEvent, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { HeldPlayBanner } from "@/domains/game-shell/components/BottomHandDock/HeldPlayBanner";
import { ReactionPauseBanner } from "@/domains/game-shell/components/BottomHandDock/ReactionPauseBanner";
import { PhaseNoticePanel } from "@/domains/game-shell/components/PhaseNoticePanel";
import type { HeldPlayData, ReactionPauseData } from "@/entities/data/types";
import { useAppStore } from "@/state/appStore";
import { AgendaOverlay } from "./AgendaOverlay";
import {
  actAs,
  mocks,
  renderWindow,
  resetAgendaWindow,
  settle,
  show,
  voter,
  type GameStateLike,
} from "./agendaOverlayHarness";

const post = vi.hoisted(() => ({ pause: vi.fn(), held: vi.fn() }));

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: mocks.gameState }),
}));
vi.mock("@/api/usePlayerData", () => ({
  // The real hook applies `select` (react-query); the mock must too, or a
  // caller selecting `tilePositions` receives the whole web-data object.
  usePlayerData: (_gameId: string, opts?: { select?: (d: typeof mocks.webData) => unknown }) => ({
    data: opts?.select ? opts.select(mocks.webData) : mocks.webData,
  }),
}));
vi.mock("@/api/useBoardEditor", () => ({
  useBoardEditor: () => mocks.api,
  useActivityFeed: () => ({ data: mocks.feed }),
}));
vi.mock("@/api/useActionCard", () => ({
  postReactionPrefs: (actor: string, change: unknown) => mocks.postReactionPrefs(actor, change),
  postReactionPause: post.pause,
  postHeld: post.held,
}));
vi.mock("@/domains/network/useNetworkMe", () => ({
  useCanActAs: () => (id: string | null | undefined) => id != null && mocks.actingAs.has(id),
  useNetworkMe: () => ({ data: { network: false, host: true, player_id: null } }),
  useIsHost: () => true,
}));
vi.mock("@/domains/game-shell/components/TurnControls/TransactionModal", () => ({
  TransactionModal: () => <div role="dialog" aria-label="Transaction" />,
}));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({ CircularFactionIcon: () => null }));

const pause: ReactionPauseData = {
  key: "agenda:1",
  label: "After an agenda is revealed",
  event: "agenda.revealed",
  subject: "p1",
  subjectColor: "red",
  openedAt: 1_000,
  pauseSeconds: 20,
  eligible: ["p2"],
  passed: [],
};

const held: HeldPlayData = {
  playerId: "p1",
  cardId: "veto",
  cardName: "Veto",
  text: "Discard that agenda and reveal 1 agenda from the top of the deck.",
  openedAt: 1_000,
  holdSeconds: 15,
  eligible: ["p2"],
  passed: [],
};

const table = (
  <>
    <AgendaOverlay />
    <HeldPlayBanner viewerId="p2" onNeedHand={() => undefined} />
    <ReactionPauseBanner viewerId="p2" onNeedHand={() => undefined} />
    <PhaseNoticePanel />
  </>
);

const council = () => screen.getByRole("dialog", { name: "Galactic Council - agenda phase" });

/** The row between the card and the ballot: the parent of the cell with the status sentence. */
const statusRow = () =>
  screen.getByRole("status", { name: "Council status" }).parentElement?.parentElement;

beforeEach(() => {
  resetAgendaWindow();
  post.pause.mockReset();
  post.held.mockReset();
  useAppStore.setState({ notice: null });
});

describe("reaction banners while the Galactic Council is open", () => {
  it.each([
    ["Reaction window", { reactionPause: pause }, post.pause],
    ["Sabotage window", { heldPlay: held }, post.held],
  ])("%s: sits in the status row and keeps its buttons", async (name, over, sent) => {
    show({}, over as Partial<GameStateLike>);
    renderWindow(table);
    await settle();
    const banner = screen.getByRole("status", { name });
    expect(statusRow()).toContainElement(banner);
    expect(banner).toHaveAttribute("data-reaction-banner");
    expect(banner).toHaveAttribute("data-tutorial-id", "reaction-banner");
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    expect(sent).toHaveBeenCalledWith("pass", "p2");
  });

  it("floats as before over the board and over another window above the Council", async () => {
    show({}, { reactionPause: pause });
    renderWindow(table);
    await settle();
    const banner = () => screen.getByRole("status", { name: "Reaction window" });
    expect(council()).toContainElement(banner());

    const battle = document.createElement("div");
    battle.setAttribute("data-fullscreen-overlay", "");
    act(() => document.body.append(battle));
    await settle();
    expect(council()).not.toContainElement(banner());
    act(() => battle.remove());
    await settle();
    expect(council()).toContainElement(banner());

    fireEvent.click(screen.getByRole("button", { name: "Show board" }));
    expect(banner()).not.toHaveAttribute("data-in-row");
  });
});

describe("a refusal of the engine in the Galactic Council", () => {
  const REFUSAL = "It is not p2's turn to vote (now: p1).";

  it("is shown once, and does not come back as a notice", async () => {
    show({ voters: { p2: voter() } });
    actAs("p2");
    // Like `post()` in useBoardEditor: the notice first, then the error.
    mocks.api.agendaVote.mockImplementationOnce(() => {
      useAppStore.getState().setNotice(REFUSAL, "error");
      return Promise.reject(new Error(REFUSAL));
    });
    renderWindow(table);
    fireEvent.click(screen.getByRole("button", { name: /^For\b/ }));
    fireEvent.click(screen.getByRole("button", { name: "All ready" }));
    fireEvent.click(screen.getByRole("button", { name: "Cast 6 votes: For" }));
    await settle();
    expect(screen.getAllByText(REFUSAL)).toHaveLength(1);
    expect(screen.getByRole("alert")).toHaveTextContent(REFUSAL);

    // The next vote lands: the line goes, the notice stays away.
    fireEvent.click(screen.getByRole("button", { name: "Cast 6 votes: For" }));
    await settle();
    expect(screen.queryByText(REFUSAL)).toBeNull();
  });

  it("leaves every other message to the notices", async () => {
    show();
    renderWindow(table);
    act(() => useAppStore.getState().setNotice("This card cannot be played now.", "error"));
    await settle();
    expect(screen.getByText("Action not allowed")).toBeTruthy();
    expect(screen.getByText("This card cannot be played now.")).toBeTruthy();
  });
});
