/*
 * One top slot for the reaction banners (T-0434, WINDOWS_REVIEW N8/N10): while a held play and a
 * reaction pause are both live, ONE frame holds both rows (held play first) - never two banners
 * painted over each other - and the frame tells decision windows how much of the top it takes.
 */
import { act, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { HeldPlayData, ReactionPauseData } from "@/entities/data/types";
import { AppModal } from "@/shared/ui/AppModal";
import { HeldPlayBanner } from "./HeldPlayBanner";
import { ReactionPauseBanner } from "./ReactionPauseBanner";
import { BANNER_SLOT_VAR, ReactionBannerStack } from "./ReactionBannerShell";

const stateRef: {
  current: { heldPlay: HeldPlayData | null; reactionPause: ReactionPauseData | null; queuedPlays: [] };
} = { current: { heldPlay: null, reactionPause: null, queuedPlays: [] } };

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: stateRef.current }),
}));
vi.mock("@/api/useActionCard", () => ({
  postReactionPause: vi.fn(),
  postHeld: vi.fn(),
  postReactionPrefs: () => Promise.resolve(),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => ({ playerData: [] }),
}));
vi.mock("@/shared/ui/PlayerTag", () => ({
  PlayerTag: ({ playerId }: { playerId: string }) => <span>{playerId}</span>,
}));

const pause: ReactionPauseData = {
  key: "3|economy.commodities_replenished|when|{}",
  label: "When commodities are replenished",
  event: "economy.commodities_replenished",
  subject: null,
  subjectColor: null,
  openedAt: 100,
  pauseSeconds: 10,
  eligible: ["p2"],
  passed: [],
};

const held: HeldPlayData = {
  playerId: "p1",
  cardId: "maneuvering_jets",
  cardName: "Maneuvering Jets",
  text: "Cancel 1 hit produced by Space Cannon.",
  openedAt: 100,
  holdSeconds: 15,
  eligible: ["p2"],
  passed: [],
};

/** The dock's wiring (BottomHandDock): the same label rule and both banners inside the stack. */
function Dock() {
  const { heldPlay, reactionPause } = stateRef.current;
  const label =
    heldPlay && reactionPause
      ? "Sabotage and reaction windows"
      : heldPlay
        ? "Sabotage window"
        : "Reaction window";
  return (
    <MemoryRouter>
      <ReactionBannerStack live={Boolean(heldPlay || reactionPause)} label={label}>
        <HeldPlayBanner viewerId="p2" onNeedHand={() => undefined} />
        <ReactionPauseBanner viewerId="p2" onNeedHand={() => undefined} />
      </ReactionBannerStack>
    </MemoryRouter>
  );
}

const frames = () => document.querySelectorAll("[data-reaction-banner]");

beforeEach(() => {
  stateRef.current = { heldPlay: null, reactionPause: null, queuedPlays: [] };
  document.documentElement.style.removeProperty(BANNER_SLOT_VAR);
});

describe("ReactionBannerStack (T-0434)", () => {
  it("both windows live: one region with two status rows, the held play first", () => {
    stateRef.current = { heldPlay: held, reactionPause: pause, queuedPlays: [] };
    render(<Dock />);
    const regions = screen.getAllByRole("region", { name: "Sabotage and reaction windows" });
    expect(regions).toHaveLength(1);
    expect(frames()).toHaveLength(1);
    const rows = within(regions[0]).getAllByRole("status");
    expect(rows).toHaveLength(2);
    const sabotage = screen.getByRole("status", { name: "Sabotage window" });
    const reaction = screen.getByRole("status", { name: "Reaction window" });
    expect(sabotage).toHaveTextContent("Maneuvering Jets");
    expect(reaction).toHaveTextContent("When commodities are replenished");
    // Rows portal in mount order; `order` puts the held play above the pause.
    expect(sabotage.style.order).toBe("0");
    expect(reaction.style.order).toBe("1");
    // Each row keeps its own Pass (two windows, two answers).
    expect(within(sabotage).getByRole("button", { name: "Pass" })).toBeTruthy();
    expect(within(reaction).getByRole("button", { name: "Pass" })).toBeTruthy();
  });

  it("one window live: the frame carries that window's name (sweep marker selector)", () => {
    stateRef.current = { heldPlay: null, reactionPause: pause, queuedPlays: [] };
    render(<Dock />);
    expect(frames()).toHaveLength(1);
    expect(frames()[0]).toHaveAttribute("aria-label", "Reaction window");
    expect(screen.getAllByRole("status", { name: "Reaction window" })).toHaveLength(1);
    expect(screen.queryByRole("status", { name: "Sabotage window" })).toBeNull();
  });

  it("nothing live: no frame at all (no empty box, no [data-reaction-banner] for body:has rules)", () => {
    render(<Dock />);
    expect(frames()).toHaveLength(0);
    expect(screen.queryByRole("region")).toBeNull();
  });

  it("a second window joining keeps the first row mounted (no timer reset)", () => {
    stateRef.current = { heldPlay: null, reactionPause: pause, queuedPlays: [] };
    const view = render(<Dock />);
    const before = screen.getByRole("status", { name: "Reaction window" });
    stateRef.current = { heldPlay: held, reactionPause: pause, queuedPlays: [] };
    view.rerender(<Dock />);
    expect(frames()).toHaveLength(1);
    expect(screen.getByRole("status", { name: "Reaction window" })).toBe(before);
  });

  it("a floating frame publishes --banner-slot-h and clears it when the window closes", () => {
    stateRef.current = { heldPlay: null, reactionPause: pause, queuedPlays: [] };
    const view = render(<Dock />);
    const root = document.documentElement.style;
    expect(root.getPropertyValue(BANNER_SLOT_VAR)).toMatch(/^\d+px$/);
    stateRef.current = { heldPlay: null, reactionPause: null, queuedPlays: [] };
    act(() => view.rerender(<Dock />));
    expect(root.getPropertyValue(BANNER_SLOT_VAR)).toBe("");
  });
});

describe("AppModal under the top slot (T-0434 step 4)", () => {
  it("a centred window's frame starts below --banner-slot-h", () => {
    render(
      <AppModal opened onClose={() => undefined} title="Secondary">
        body
      </AppModal>,
    );
    const dialog = screen.getByRole("dialog", { name: "Secondary" });
    const inner = dialog.parentElement as HTMLElement;
    expect(inner.style.paddingTop).toContain("--banner-slot-h");
  });

  it("a full-screen window keeps its own frame", () => {
    render(
      <AppModal opened fullScreen onClose={() => undefined} title="Battle">
        body
      </AppModal>,
    );
    const dialog = screen.getByRole("dialog", { name: "Battle" });
    expect((dialog.parentElement as HTMLElement).style.paddingTop).not.toContain("--banner-slot-h");
  });
});
