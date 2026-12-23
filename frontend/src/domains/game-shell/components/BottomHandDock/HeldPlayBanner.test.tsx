import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ActivityFeed } from "@/api/useBoardEditor";
import type { GameState, HeldPlayData } from "@/entities/data/types";
import { useSettingsStore } from "@/state/appStore";
import type { ActivityContext } from "../ActivityPanel/describeActivity";
import { postHeld } from "@/api/useActionCard";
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

function show(viewer: string | null = "p1", playing = false) {
  return render(
    <MemoryRouter>
      <HeldPlayBanner viewerId={viewer} onNeedHand={vi.fn()} playing={playing} />
    </MemoryRouter>,
  );
}

describe("HeldPlayBanner (T-0517)", () => {
  beforeEach(() => {
    localStorage.clear();
    useSettingsStore.getState().updateSettings({ showRecentActivity: false });
    gameRef.current = { heldPlay: heldPlay() } as GameState;
    feedRef.current = feed;
    vi.mocked(postHeld).mockClear();
  });

  it("dragging Sabotage asks for more time once and never stops a clock (54.11)", () => {
    show("p1", true);
    expect(vi.mocked(postHeld).mock.calls).toEqual([["wait", "p1"]]);
  });

  it("solo: no time limit and no More time", () => {
    gameRef.current = { heldPlay: heldPlay({ holdSeconds: null }) } as GameState;
    show("p1", true);
    expect(screen.queryByText(/up to/)).toBeNull();
    expect(screen.queryByRole("button", { name: "+10s" })).toBeNull();
    expect(postHeld).not.toHaveBeenCalled();
  });

  it("the release probe is claimed by the viewer, not the card owner", () => {
    vi.useFakeTimers();
    try {
      const owner = heldPlay().playerId; // "p2" played the card; the viewer is p1
      show("p1");
      vi.advanceTimersByTime(1000);
      const release = vi.mocked(postHeld).mock.calls.find(([action]) => action === "release");
      expect(release?.[1]).toBe("p1");
      expect(release?.[1]).not.toBe(owner);
    } finally {
      vi.useRealTimers();
    }
  });

  it("a restored window (Sabotage cancelled) is a new window: automatic More time asks again", () => {
    const showRestores = (restores: number) => {
      gameRef.current = { heldPlay: heldPlay({ restores }) } as GameState;
      return show("p1", true);
    };
    const view = showRestores(0);
    expect(postHeld).toHaveBeenCalledTimes(1);
    expect(postHeld).toHaveBeenCalledWith("wait", "p1");
    vi.mocked(postHeld).mockClear();
    // Same card, same opening time, one restore more: still playing -> asks again (the fresh
    // window's "More time" was already used before the restore, in the previous window).
    gameRef.current = { heldPlay: heldPlay({ restores: 1, askedForTime: [] }) } as GameState;
    view.rerender(
      <MemoryRouter>
        <HeldPlayBanner viewerId="p1" onNeedHand={vi.fn()} playing />
      </MemoryRouter>,
    );
    expect(postHeld).toHaveBeenCalledWith("wait", "p1");
  });

  it("a player the engine passed for may still click Pass", () => {
    gameRef.current = { heldPlay: heldPlay({ passed: ["p1"], answered: [] }) } as GameState;
    show();
    fireEvent.click(screen.getByRole("button", { name: "Pass" }));
    expect(postHeld).toHaveBeenCalledWith("pass", "p1");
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
