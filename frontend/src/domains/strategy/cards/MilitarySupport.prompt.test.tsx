/*
 * Military Support (PAX, T-0214): while the Sol player resolves a strategy card ability the
 * note's holder may play it, so the strategy window offers it right there instead of only in
 * the collapsed hand dock. The row must not appear when the note is not playable, and the
 * primary windows must stay untouched.
 */
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PromissoryPlayability } from "@/api/useFactionComponents";
import type { StrategyPrompt } from "../strategyPrompt";
import { PromptShell } from "../PromptParts";
import { ImperialSecondary } from "./Imperial";

const playable: Record<string, Record<string, PromissoryPlayability>> = {};

vi.mock("@/api/useBoardEditor", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/useBoardEditor")>()),
  useActivityFeed: () => ({
    data: { players: { p1: { is_bot: false }, p2: { is_bot: false } } },
  }),
}));

vi.mock("@/api/useFactionComponents", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/useFactionComponents")>()),
  usePromissoryPlayability: (playerId: string | null) => ({
    data: (playerId ? playable[playerId] : undefined) ?? {},
  }),
}));

vi.mock("@/domains/network/useNetworkMe", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/domains/network/useNetworkMe")>()),
  // Local game: every human at the screen is checked, like the hand-reaction rows.
  useNetworkMe: () => ({ data: { network: false, authenticated: true, player_id: null, host: true } }),
}));

vi.mock("@/domains/game-shell/components/TurnControls/ActionCardPlayModal", () => ({
  ActionCardPlayModal: (props: { cardId: string; playerId: string; kind?: string }) => (
    <div
      data-testid="note-modal"
      data-card={props.cardId}
      data-player={props.playerId}
      data-kind={props.kind}
    />
  ),
}));

function setMilitarySupport(playerId: string, isPlayable: boolean) {
  playable[playerId] = {
    ms: {
      note_id: "ms",
      template: "ms",
      owner_id: "p1",
      playable: isPlayable,
      reason: isPlayable ? null : "Military Support is played when the Sol player performs a strategy card ability.",
      implemented: true,
      reaction: true,
    },
  };
}

const shell = { hue: "#0071b8", initiative: 8, title: "Imperial" };

const secondary: StrategyPrompt = {
  kind: "secondary",
  initiative: 8,
  step: null,
  draft: {},
  options: { unscored: [], secret_deck: 3 },
};

function renderSecondary() {
  return render(
    <ImperialSecondary
      prompt={secondary}
      shell={shell}
      responder={undefined}
      players={[]}
      busy={false}
      submit={vi.fn()}
      back={vi.fn()}
    />,
  );
}

afterEach(() => {
  cleanup();
  for (const key of Object.keys(playable)) delete playable[key];
});

describe("Military Support in the strategy window (PAX)", () => {
  it("offers the note in a secondary window and opens the note play flow", () => {
    setMilitarySupport("p2", true);
    renderSecondary();

    const button = screen.getByRole("button", { name: "Play Military Support" });
    expect(screen.getByText(/can play/)).toBeTruthy();
    // T-0217: the note shows as its ticket chip (button named after the note), not bare text.
    const row = screen.getByRole("group", { name: "Military Support can be played" });
    expect(within(row).getByRole("button", { name: /^Military Support/ })).toBeTruthy();

    fireEvent.click(button);

    const modal = screen.getByTestId("note-modal");
    expect(modal.getAttribute("data-kind")).toBe("note");
    expect(modal.getAttribute("data-card")).toBe("ms");
    expect(modal.getAttribute("data-player")).toBe("p2");
  });

  it("shows nothing when the note is not playable now", () => {
    setMilitarySupport("p2", false);
    renderSecondary();

    expect(screen.queryByRole("button", { name: "Play Military Support" })).toBeNull();
  });

  it("keeps the primary window free of the Military Support row", () => {
    setMilitarySupport("p2", true);
    render(
      <PromptShell hue={shell.hue} initiative={8} title="Imperial" badge="Primary">
        <p>Primary step</p>
      </PromptShell>,
    );

    expect(screen.queryByRole("button", { name: "Play Military Support" })).toBeNull();
    expect(screen.queryByRole("group", { name: "Military Support can be played" })).toBeNull();
  });
});
