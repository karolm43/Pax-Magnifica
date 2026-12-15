import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ActivityFeed } from "@/api/useBoardEditor";
import type { GameState, HeldPlayData } from "@/entities/data/types";
import { useSettingsStore } from "@/state/appStore";
import type { ActivityContext } from "../ActivityPanel/describeActivity";
import { HeldPlayBanner } from "./HeldPlayBanner";

const ctx: ActivityContext = {
  players: {},
  systemName: (pos) => pos,
  systemHint: () => "",
};

const gameRef: { current: GameState | null } = { current: null };
const feedRef: { current: ActivityFeed | null } = { current: null };

vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: gameRef.current }),
}));
vi.mock("@/api/useActionCard", () => ({
  postHeld: vi.fn(() => Promise.resolve()),
}));
vi.mock("@/state/useGameContext", () => ({
  useGameData: () => null,
}));
vi.mock("@/api/useBoardEditor", () => ({
  useActivityFeed: () => ({ data: feedRef.current }),
}));
vi.mock("../ActivityPanel/useActivityContext", () => ({
  useActivityContext: () => ctx,
}));

const heldPlay = (over: Partial<HeldPlayData> = {}): HeldPlayData => ({
  playerId: "p2",
  cardId: "actioncard:sabotage",
  cardName: "Sabotage",
  text: "Cancel an action card.",
  openedAt: 100,
  holdSeconds: 30,
  eligible: ["p1"],
  passed: [],
  ...over,
});

const feed: ActivityFeed = {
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
};

function show(viewer: string | null = "p1") {
  return render(
    <MemoryRouter>
      <HeldPlayBanner viewerId={viewer} onNeedHand={vi.fn()} />
    </MemoryRouter>,
  );
}

describe("HeldPlayBanner (T-0517)", () => {
  beforeEach(() => {
    localStorage.clear();
    useSettingsStore.getState().updateSettings({ showRecentActivity: false });
    gameRef.current = { heldPlay: heldPlay() } as GameState;
    feedRef.current = feed;
  });

  it("'What just happened': the toggle expands and collapses the recent list", () => {
    show();
    const toggle = screen.getByRole("button", { name: "What just happened" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("list", { name: "Recent activity" })).toBeNull();

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("list", { name: "Recent activity" })).toBeTruthy();
    expect(screen.getByText("Round 1 begins")).toBeTruthy();

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("list", { name: "Recent activity" })).toBeNull();
  });

  it("a visible heading names the window and the held card, Sabotage included (T-0563, AG-20)", () => {
    show();
    screen.getByRole("status", { name: "Sabotage window" });
    expect(screen.getByRole("heading", { name: "Sabotage window Played: Sabotage" })).toBeTruthy();
  });

  it("the card owner reads 'You play' in the heading", () => {
    show("p2");
    expect(screen.getByRole("heading", { name: /^Sabotage window You play: Sabotage$/ })).toBeTruthy();
  });

  it("banner text styles never reach into RecentActivity's spans", () => {
    // The old `.text span` rule restyled every span inside "What just happened";
    // only the banner's own direct-child spans may be dimmed (T-0424 review).
    const css = readFileSync(resolve(__dirname, "HeldPlayBanner.module.css"), "utf-8");
    expect(css).not.toMatch(/\.text\s+span/);
    expect(css).toMatch(/\.text\s*>\s*span/);
  });
});
