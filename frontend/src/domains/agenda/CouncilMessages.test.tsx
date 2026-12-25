/*
 * Messages of the table while the Galactic Council is open (T-0056): a refusal of the engine is
 * shown once, by the action that caused it.
 */
import { act, fireEvent, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PhaseNoticePanel } from "@/domains/game-shell/components/PhaseNoticePanel";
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
} from "./agendaOverlayHarness";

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

const table = (
  <>
    <AgendaOverlay />
    <PhaseNoticePanel />
  </>
);

beforeEach(() => {
  resetAgendaWindow();
  useAppStore.setState({ notice: null });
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
