import { StrictMode } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ActivityFeed } from "@/api/useBoardEditor";
import type { GameState, HeldPlayData } from "@/entities/data/types";
import { useAppStore, useSettingsStore } from "@/state/appStore";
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

  it("'What just happened' (T-0886): the important list is open without a click, no toggle", () => {
    show();
    expect(screen.queryByRole("button", { name: "What just happened" })).toBeNull();
    expect(screen.getByRole("list", { name: "Recent activity" })).toBeTruthy();
    expect(screen.getByText("Round 1 begins")).toBeTruthy();
  });

  it("the window story and pass line are visible from the facts (T-0886)", () => {
    gameRef.current = {
      heldPlay: heldPlay({
        facts: {
          actor: "p2",
          target: null,
          attacker: null,
          defender: null,
          system: "18",
          planet: null,
          units: [],
          hits: null,
          hitsBy: {},
          hitsLeft: null,
          card: "actioncard:sabotage",
          kind: null,
        },
      }),
    } as GameState;
    show();
    expect(screen.getByText(/played actioncard:sabotage in 18/)).toBeTruthy();
    expect(
      screen.getByText("If you pass: the card resolves unless somebody cancels it."),
    ).toBeTruthy();
  });

  const sabotageResult = (seq: number, cancelled = false) =>
    ({
      heldPlay: heldPlay(),
      lastWindowResult: {
        seq,
        kind: "sabotage",
        label: null,
        cardId: "dh1",
        playedBy: ["p1"],
        cancelled,
      },
    }) as GameState;
  const rerenderHeld = (view: ReturnType<typeof render>) =>
    view.rerender(
      <MemoryRouter>
        <HeldPlayBanner viewerId="p1" onNeedHand={vi.fn()} />
      </MemoryRouter>,
    );

  it("first window of a game fires; a rewound (lower) seq stays silent until beaten (T-0886)", () => {
    useAppStore.setState({ notice: null });
    const view = show(); // mounts with NO result
    gameRef.current = sabotageResult(7, true);
    rerenderHeld(view);
    // Mounted with null: the first result is a real close - it fires.
    expect(useAppStore.getState().notice).toEqual({
      text: "p1 cancelled Direct Hit.",
      kind: "info",
      ttlMs: 4000,
    });
    const fired = useAppStore.getState().notice;
    gameRef.current = sabotageResult(3); // Undo rewinds the seq
    rerenderHeld(view);
    expect(useAppStore.getState().notice).toBe(fired); // silent reset
    gameRef.current = sabotageResult(4);
    rerenderHeld(view);
    expect(useAppStore.getState().notice).not.toBe(fired); // higher seq fires again
    expect(useAppStore.getState().notice).toEqual({
      text: "Direct Hit resolved.",
      kind: "info",
      ttlMs: 4000,
    });
    gameRef.current = { heldPlay: heldPlay(), lastWindowResult: null } as GameState;
    rerenderHeld(view);
    const afterNull = useAppStore.getState().notice;
    gameRef.current = sabotageResult(1);
    rerenderHeld(view);
    expect(useAppStore.getState().notice).not.toBe(afterNull); // null reset, seq 1 fires
  });

  it("a result already present at mount is silent (reload), the next one fires (T-0886)", () => {
    useAppStore.setState({ notice: null });
    gameRef.current = sabotageResult(9);
    const view = show();
    expect(useAppStore.getState().notice).toBeNull();
    gameRef.current = sabotageResult(10);
    rerenderHeld(view);
    expect(useAppStore.getState().notice).toEqual({
      text: "Direct Hit resolved.",
      kind: "info",
      ttlMs: 4000,
    });
  });

  it("StrictMode: the close notice fires exactly once (T-0886)", () => {
    useAppStore.setState({ notice: null });
    const spy = vi.spyOn(useAppStore.getState(), "setNotice");
    try {
      const view = render(
        <StrictMode>
          <MemoryRouter>
            <HeldPlayBanner viewerId="p1" onNeedHand={vi.fn()} />
          </MemoryRouter>
        </StrictMode>,
      );
      gameRef.current = sabotageResult(5);
      view.rerender(
        <StrictMode>
          <MemoryRouter>
            <HeldPlayBanner viewerId="p1" onNeedHand={vi.fn()} />
          </MemoryRouter>
        </StrictMode>,
      );
      expect(spy).toHaveBeenCalledTimes(1);
      expect(spy).toHaveBeenCalledWith("Direct Hit resolved.", "info", 4000);
    } finally {
      spy.mockRestore();
    }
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
