import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it, vi } from "vitest";

/*
 * T-0492: the hand dock clears its neighbours.
 *  - PT-07: the hand-limit hint is a row of the dock header (it counts in --hand-dock-clear), not a
 *    floating plate over a decision window's Confirm row.
 *  - PT-08: a fan wider than the dock fades out at the right edge and offers a "+N more" button.
 */

const HAND = Array.from({ length: 10 }, (_, i) => `ac${i}`);

vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => ({
    discordId: "p1",
    faction: "sol",
    flexibleDisplayName: "Player One",
    techs: [],
    relics: [],
    exhaustedRelics: [],
    frontierCards: [],
  }),
}));
vi.mock("@/domains/game-shell/components/SecretHand/usePlayerHand", () => ({
  usePlayerHand: () => ({
    data: { actionCards: HAND, secretObjectives: [], promissoryNotes: [], claimableObjectives: [] },
  }),
}));
vi.mock("@/api/useActionCard", () => ({
  postDiscardExcess: vi.fn(),
  useActionCardPlayability: () => ({ data: {} }),
  useHandLimit: () => ({ data: { discard: 3, handLimit: 7 } }),
}));
vi.mock("@/api/useRelics", () => ({ useRelicPlayability: () => ({ data: undefined }) }));
vi.mock("@/api/useFactionComponents", () => ({
  usePromissoryPlayability: () => ({ data: undefined }),
}));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: {} }) }));
vi.mock("@/api/fetchJson", () => ({ fetchJson: () => Promise.resolve({ components: [] }) }));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => undefined }));
vi.mock("@/hooks/useFactionColors", () => ({ useFactionColors: () => ({}) }));
vi.mock("@/shared/ui/CircularFactionIcon", () => ({ CircularFactionIcon: () => null }));
vi.mock("@/domains/navigation/useTableView", () => ({ useTableView: () => "map" }));
vi.mock("@/domains/navigation/cleanView", () => ({ leaveCleanView: () => {} }));
vi.mock("@/shared/audio/uiSounds", () => ({ playUi: () => {} }));
vi.mock("./useDockCovered", () => ({ useDockCovered: () => false }));
vi.mock("./useHandDockClear", () => ({ useHandDockClear: () => {} }));
vi.mock("./UndoControls", () => ({ UndoControls: () => null }));
vi.mock("./HoldControls", () => ({ HoldControls: () => null }));
vi.mock("./BoostsButton", () => ({ BoostsButton: () => null }));
vi.mock("./SecondaryQueueChip", () => ({ SecondaryQueueChip: () => null }));
vi.mock("./ReactionPauseBanner", () => ({ ReactionPauseBanner: () => null }));
vi.mock("./HeldPlayBanner", () => ({ HeldPlayBanner: () => null }));
vi.mock("./ReactionBannerShell", () => ({ ReactionBannerStack: () => null }));
vi.mock("./ClaimableObjectivesBanner", () => ({ ClaimableObjectivesBanner: () => null }));
vi.mock("./reactionPlayables", () => ({
  reactionPlayables: () => [],
  useDismissedReactionKeys: () => [],
}));
vi.mock("./reactionReady", () => ({ readyReactions: () => [] }));
vi.mock("@/domains/relics/RelicForgePanel", () => ({ RelicForgePanel: () => null }));
vi.mock("@/domains/player/components/Tech", () => ({ Tech: () => null }));
vi.mock("@/domains/game-shell/components/TurnControls/ActionCardPlayModal", () => ({
  ActionCardPlayModal: () => null,
}));
vi.mock("@/domains/game-shell/components/TurnControls/FactionComponentUseModal", () => ({
  FactionComponentUseModal: () => null,
}));
vi.mock("./HandCard", async (importActual) => ({
  ...(await importActual<typeof import("./HandCard")>()),
  HandCard: ({ id }: { id: string }) => <button type="button">{id}</button>,
}));

import { BottomHandDock, HandFan } from "./BottomHandDock";

const dockCss = readFileSync(resolve(__dirname, "BottomHandDock.module.css"), "utf-8");
const block = (selector: string) =>
  new RegExp(`${selector.replace(/[.[\]]/g, "\\$&")}\\s*\\{([^}]*)\\}`).exec(dockCss)?.[1] ?? "";

/** Lays the fan out as a browser would: 84 px tiles + 8 px gap in a `width` px strip. */
function layOut(fan: HTMLElement, width: number, scrollLeft = 0) {
  const tiles = Array.from(fan.children) as HTMLElement[];
  tiles.forEach((tile, i) => {
    Object.defineProperty(tile, "offsetLeft", { configurable: true, value: 10 + i * 92 });
    Object.defineProperty(tile, "offsetWidth", { configurable: true, value: 84 });
  });
  Object.defineProperty(fan, "clientWidth", { configurable: true, value: width });
  Object.defineProperty(fan, "scrollWidth", { configurable: true, value: 20 + tiles.length * 92 });
  Object.defineProperty(fan, "scrollLeft", { configurable: true, value: scrollLeft });
  fireEvent.scroll(fan);
}

describe("HandFan: a long hand shows that more cards remain (PT-08)", () => {
  it("adds a right-edge fade and a '+N more' button while tiles remain past the edge", async () => {
    render(
      <HandFan size={10}>
        {HAND.map((id) => (
          <button key={id} type="button">
            {id}
          </button>
        ))}
      </HandFan>,
    );
    const fan = screen.getByRole("tabpanel");
    // Nothing measured yet (jsdom has no layout): no cue for a fan that fits.
    expect(screen.queryByRole("button", { name: /more card/ })).toBeNull();

    // 10 tiles in a 560 px strip: tiles 6-10 end past the edge (6th ends at 10+5*92+84 = 554 -> fits).
    layOut(fan, 560);
    const more = await screen.findByRole("button", { name: "Show 4 more cards" });
    expect(fan.parentElement).toHaveAttribute("data-more");

    const scrollBy = vi.fn();
    fan.scrollBy = scrollBy as unknown as typeof fan.scrollBy;
    fireEvent.click(more);
    expect(scrollBy).toHaveBeenCalledWith(expect.objectContaining({ left: 448 }));

    // Scrolled to the end: the cue and the fade go away.
    layOut(fan, 560, 960 - 560);
    await waitFor(() => expect(screen.queryByRole("button", { name: /more card/ })).toBeNull());
    expect(fan.parentElement).not.toHaveAttribute("data-more");
  });

  it("the fade and cue are styled on the fan's own frame", () => {
    expect(block(".fanFrame[data-more]::after")).toMatch(/linear-gradient/);
    expect(block(".fanMore")).toMatch(/position:\s*absolute/);
  });
});

describe("BottomHandDock: the hand-limit hint sits in the dock header (PT-07)", () => {
  it("renders the hint as a header row of 'Your hand', above the card fan, not floating", () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter>
          <BottomHandDock />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    const dock = screen.getByRole("region", { name: "Your hand" });
    const hint = within(dock).getByRole("status");
    expect(hint).toHaveTextContent("Hand limit 7: drag 3 action cards onto the discard pile.");
    // Between the header bar (tabs) and the fan: part of the dock's own height.
    const tabs = within(dock).getByRole("tablist", { name: "Hand category" });
    const fan = within(dock).getByRole("tabpanel");
    expect(tabs.compareDocumentPosition(hint) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(hint.compareDocumentPosition(fan) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(fan.contains(hint)).toBe(false);
    // In flow, not a plate above the dock over another window's buttons.
    const css = block(".discardBanner");
    expect(css).not.toMatch(/position:\s*absolute|bottom:\s*calc\(100%/);
    // All 10 cards are in the fan.
    expect(within(fan).getAllByRole("button")).toHaveLength(HAND.length);
  });
});
