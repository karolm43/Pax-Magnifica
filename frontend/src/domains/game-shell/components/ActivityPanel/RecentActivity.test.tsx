import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ActivityEntry, ActivityFeed } from "@/api/useBoardEditor";
import { useSettingsStore } from "@/state/appStore";
import { RecentActivity } from "./RecentActivity";
import type { ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "blue", display_name: "Ala", is_bot: false },
    p2: { faction: "nekro", color: "red", display_name: "Bob", is_bot: false },
  },
  systemName: (pos) => pos,
  systemHint: () => "",
};

/** A `round.start` entry: the feed wording is "Round <subject> begins". */
function roundEntry(seq: number, round: number, kind: "turn" | "godmode" = "turn"): ActivityEntry {
  return {
    seq,
    is_current: true,
    created_at: null,
    activity: {
      kind,
      action: "round.start",
      actor_id: null,
      target_id: null,
      subject: String(round),
      detail: null,
      round,
      phase: "action",
      facts: [],
    },
  };
}

const feedRef: { current: { data: ActivityFeed | null; calls: number } } = {
  current: { data: null, calls: 0 },
};

vi.mock("@/api/useBoardEditor", () => ({
  useActivityFeed: () => {
    feedRef.current.calls += 1;
    return { data: feedRef.current.data };
  },
}));
vi.mock("./useActivityContext", () => ({ useActivityContext: () => ctx }));

function setFeed(entries: ActivityFeed["entries"], current_seq: number | null = null) {
  feedRef.current = {
    calls: 0,
    data: { entries, players: {} as ActivityFeed["players"], current_seq },
  };
}

describe("RecentActivity — 'What just happened' (T-0424)", () => {
  beforeEach(() => {
    localStorage.clear();
    useSettingsStore.getState().updateSettings({ showRecentActivity: false });
    setFeed([]);
  });

  it("collapsed by default: toggle only, and the feed is not even queried", () => {
    render(<RecentActivity />);
    const toggle = screen.getByRole("button", { name: "What just happened" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("list", { name: "Recent activity" })).toBeNull();
    expect(feedRef.current.calls).toBe(0);
    // The toggle must not steal focus (decision windows own Enter/Esc).
    expect(document.activeElement).toBe(document.body);
  });

  it("opened: the last five current entries, newest first, in feed wording", () => {
    setFeed([
      roundEntry(1, 1),
      roundEntry(2, 2),
      roundEntry(3, 3),
      roundEntry(4, 4),
      roundEntry(5, 5),
      roundEntry(6, 6),
      roundEntry(7, 7),
      roundEntry(8, 8, "godmode"),
      roundEntry(9, 9),
    ], 7);
    render(<RecentActivity />);
    fireEvent.click(screen.getByRole("button", { name: "What just happened" }));

    const list = screen.getByRole("list", { name: "Recent activity" });
    const items = within(list).getAllByRole("listitem").map((li) => li.textContent ?? "");
    // Rounds 9 (undone past current_seq) and 8 (God Mode) never reach a player here;
    // only the last five in-state entries, newest first, as in the feed.
    expect(items).toEqual([
      "Round 7 begins",
      "Round 6 begins",
      "Round 5 begins",
      "Round 4 begins",
      "Round 3 begins",
    ]);
    expect(feedRef.current.calls).toBeGreaterThan(0);
  });

  it("an entry the panel hides by default (God Mode) is hidden here too (T-0517)", () => {
    // One filter for both lists: the panel's default "All" view drops God-Mode
    // edits via `matchesActivityFilter`; RecentActivity reuses that same function.
    setFeed([roundEntry(1, 1), roundEntry(2, 8, "godmode"), roundEntry(3, 2)]);
    render(<RecentActivity />);
    fireEvent.click(screen.getByRole("button", { name: "What just happened" }));

    const list = screen.getByRole("list", { name: "Recent activity" });
    const items = within(list).getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(items).toEqual(["Round 2 begins", "Round 1 begins"]);
    expect(screen.queryByText("Round 8 begins")).toBeNull();
  });

  it("the open choice is persisted and survives a remount (reload)", () => {
    setFeed([roundEntry(1, 1)]);
    const first = render(<RecentActivity />);
    fireEvent.click(screen.getByRole("button", { name: "What just happened" }));
    expect(useSettingsStore.getState().settings.showRecentActivity).toBe(true);
    expect(JSON.parse(localStorage.getItem("ti4_settings") ?? "{}")).toMatchObject({
      showRecentActivity: true,
    });

    first.unmount();
    render(<RecentActivity />);
    expect(screen.getByRole("button", { name: "What just happened" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    expect(screen.getByRole("list", { name: "Recent activity" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "What just happened" }));
    expect(screen.queryByRole("list", { name: "Recent activity" })).toBeNull();
    expect(JSON.parse(localStorage.getItem("ti4_settings") ?? "{}")).toMatchObject({
      showRecentActivity: false,
    });
  });

  it("important variant (T-0886): always open, last 3 important events, passes dropped", () => {
    setFeed([
      roundEntry(1, 1),
      roundEntry(2, 2),
      {
        seq: 3,
        is_current: true,
        created_at: null,
        activity: {
          kind: "turn",
          action: "reactions.passed",
          actor_id: null,
          target_id: null,
          subject: "After the combat roll",
          detail: null,
          round: 2,
          phase: "action",
          facts: [],
        },
      },
      roundEntry(4, 3),
      roundEntry(5, 4),
    ]);
    render(<RecentActivity variant="important" limit={3} />);
    // No toggle, no click needed, and the grouped pass never shows.
    expect(screen.queryByRole("button", { name: "What just happened" })).toBeNull();
    const list = screen.getByRole("list", { name: "Recent activity" });
    const items = within(list).getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(items).toEqual(["Round 4 begins", "Round 3 begins", "Round 2 begins"]);
  });

  it("important variant: a real event carrying pass facts shows the event without pass lines", () => {
    const withFacts = roundEntry(1, 1);
    setFeed([
      {
        ...withFacts,
        activity: {
          ...withFacts.activity,
          facts: [
            { type: "reactions_passed", player_id: "p1", detail: "After the combat roll" },
          ] as ActivityFeed["entries"][number]["activity"]["facts"],
        },
      },
    ]);
    render(<RecentActivity variant="important" limit={3} />);
    const list = screen.getByRole("list", { name: "Recent activity" });
    const items = within(list).getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(items).toEqual(["Round 1 begins"]);
    expect(list.textContent).not.toContain("passed");
  });

  it("important variant: a pass entry whose queued play resolved shows the play, not the pass", () => {
    setFeed([
      {
        seq: 1,
        is_current: true,
        created_at: null,
        activity: {
          kind: "turn",
          action: "reactions.passed",
          actor_id: null,
          target_id: null,
          subject: "After the combat roll",
          detail: null,
          round: 1,
          phase: "action",
          facts: [
            { type: "reactions_passed", player_id: "p1", detail: "After the combat roll" },
            { type: "queued_played", player_id: "p2", detail: "action_card", value: "dh1" },
          ] as ActivityFeed["entries"][number]["activity"]["facts"],
        },
      },
    ]);
    render(<RecentActivity variant="important" limit={3} />);
    const list = screen.getByRole("list", { name: "Recent activity" });
    expect(list.textContent).toContain("played");
    expect(list.textContent).not.toContain("passed");
  });

  it("an empty feed says so in the feed's own words", () => {
    render(<RecentActivity />);
    fireEvent.click(screen.getByRole("button", { name: "What just happened" }));
    expect(
      screen.getByText("Nothing has happened yet. Player actions will show up here."),
    ).toBeTruthy();
    expect(screen.queryByRole("list", { name: "Recent activity" })).toBeNull();
  });
});
