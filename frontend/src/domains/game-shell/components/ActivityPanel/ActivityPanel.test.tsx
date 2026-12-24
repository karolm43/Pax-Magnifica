import { StrictMode } from "react";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Activity, ActivityEntry, ActivityFeed } from "@/api/useBoardEditor";
import type { ActivityContext } from "./describeActivity";
import { describeActivity } from "./describeActivity";
import { ActivityPanel } from "./ActivityPanel";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "blue", display_name: "Ala", faction_name: "Sol", is_bot: false },
    p2: { faction: "nekro", color: "red", display_name: "Bob", faction_name: "Nekro", is_bot: false },
  },
  systemName: (pos) => (pos === "105" ? "Mecatol Rex" : pos === "101" ? "Jord" : pos),
  systemHint: () => "",
};

const seatRef: { current: { discordId: string | null } } = { current: { discordId: "p1" } };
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
vi.mock("@/hooks/useViewerSeat", () => ({ useViewerSeat: () => seatRef.current }));
vi.mock("./describeActivity", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./describeActivity")>();
  return { ...actual, describeActivity: vi.fn(actual.describeActivity) };
});

function makeEntry(
  seq: number,
  activity: Partial<Activity> = {},
  createdAt: number | null = null,
): ActivityEntry {
  return {
    seq,
    is_current: true,
    created_at: createdAt,
    activity: {
      kind: "tactical",
      action: "tactical.activate",
      actor_id: "p1",
      target_id: null,
      subject: "105",
      detail: null,
      round: 1,
      phase: "ACTION",
      turn_player: "p1",
      step: "ACTIVATION",
      facts: [],
      ...activity,
    },
  };
}

function setFeed(entries: ActivityEntry[], currentSeq: number | null = null) {
  feedRef.current = {
    calls: 0,
    data: { entries, players: ctx.players, current_seq: currentSeq },
  };
}

function renderPanel() {
  return render(
    <StrictMode>
      <ActivityPanel />
    </StrictMode>,
  );
}

function readBlobText(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () =>
      resolve(typeof reader.result === "string" ? reader.result : "");
    reader.onerror = () => reject(reader.error ?? new Error("read failed"));
    reader.readAsText(blob);
  });
}

let lastBlob: Blob | null = null;
let lastDownload: string | null = null;
const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (
  this: HTMLAnchorElement,
) {
  lastDownload = this.download;
});

beforeEach(() => {
  localStorage.clear();
  seatRef.current = { discordId: "p1" };
  lastBlob = null;
  lastDownload = null;
  Object.defineProperty(URL, "createObjectURL", {
    configurable: true,
    value: vi.fn((blob: Blob) => {
      lastBlob = blob;
      return "blob:activity";
    }),
  });
  Object.defineProperty(URL, "revokeObjectURL", {
    configurable: true,
    value: vi.fn(),
  });
  setFeed([]);
});

afterEach(() => {
  clickSpy.mockClear();
  vi.mocked(describeActivity).mockClear();
});

describe("ActivityPanel turn log (T-0584)", () => {
  it("shows entries chronologically, oldest at the top and newest at the bottom, with header times", () => {
    setFeed([
      makeEntry(1, { action: "tactical.activate", subject: "105" }, 1_000_000),
      makeEntry(2, { action: "tactical.end", subject: null, step: null }, 1_000_060),
    ]);
    renderPanel();

    const older = screen.getByText(/activated/);
    const newer = screen.getByText(/finished the tactical action/);
    expect(older.compareDocumentPosition(newer) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    const roundButton = screen.getByRole("button", { name: "Round 1" });
    expect(roundButton.querySelector("time")?.textContent).toMatch(/^\d{2}:\d{2}$/);
    const phaseButton = screen.getByRole("button", { name: "Action phase" });
    expect(phaseButton.querySelector("time")?.textContent).toMatch(/^\d{2}:\d{2}$/);
    const turnButton = screen.getByRole("button", { name: "Sol's turn" });
    expect(turnButton.querySelector("time")?.textContent).toMatch(/^\d{2}:\d{2}$/);
    // The line keeps its time only as a tooltip, never as visible relative text.
    expect(older.closest("[title]")?.getAttribute("title")).toBeTruthy();
    expect(screen.queryByText(/just now|m ago|h ago/)).toBeNull();
  });

  it("folds a turn, hiding its lines, and keeps the fold across new entries", () => {
    setFeed([
      makeEntry(1, { action: "tactical.activate" }),
      makeEntry(2, { action: "tactical.end", step: null }),
    ]);
    const { rerender } = renderPanel();

    const turnButton = screen.getByRole("button", { name: /Sol's turn/ });
    expect(turnButton).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText(/activated/)).toBeInTheDocument();
    fireEvent.click(turnButton);
    expect(turnButton).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText(/activated/)).toBeNull();

    setFeed([
      makeEntry(1, { action: "tactical.activate" }),
      makeEntry(2, { action: "tactical.end", step: null }),
      makeEntry(3, { action: "tactical.move", subject: "105", step: "MOVEMENT" }),
    ]);
    rerender(
      <StrictMode>
        <ActivityPanel />
      </StrictMode>,
    );
    expect(screen.getByRole("button", { name: /Sol's turn/ })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    expect(screen.queryByText(/moved/)).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: /Sol's turn/ }));
    expect(screen.getByText(/moved/)).toBeInTheDocument();
  });

  it("folds phases and rounds too, and step headings group lines inside a turn", () => {
    setFeed([
      makeEntry(1, { action: "tactical.activate", step: "ACTIVATION" }),
      makeEntry(2, { action: "tactical.move", step: "MOVEMENT" }),
      makeEntry(3, { action: "tactical.produce", step: "PRODUCTION" }),
    ]);
    renderPanel();

    expect(screen.getByRole("button", { name: "Movement" })).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("button", { name: "Production" })).toBeInTheDocument();
    expect(screen.getByText(/moved/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Movement" }));
    expect(screen.queryByText(/moved/)).toBeNull();
    expect(screen.getByText(/produced/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Action phase/ }));
    expect(screen.queryByText(/produced/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Round 1/ }));
    expect(screen.queryByRole("button", { name: /Action phase/ })).toBeNull();
  });

  it("search hides non-matching lines (using resolved names) and empty groups", () => {
    setFeed([
      makeEntry(1, { action: "tactical.activate", subject: "105", actor_id: "p1" }),
      makeEntry(2, {
        action: "tech.research",
        subject: "gd",
        actor_id: "p2",
        turn_player: "p2",
        step: null,
        kind: "misc",
      }),
    ]);
    renderPanel();

    const search = screen.getByRole("searchbox", { name: "Search the log" });
    fireEvent.change(search, { target: { value: "gravity" } });
    expect(screen.getByText(/researched/)).toBeInTheDocument();
    expect(screen.queryByText(/activated/)).toBeNull();
    expect(screen.queryByRole("button", { name: /Sol's turn/ })).toBeNull();

    fireEvent.change(search, { target: { value: "mecatol" } });
    expect(screen.getByText(/activated/)).toBeInTheDocument();
    expect(screen.queryByText(/researched/)).toBeNull();

    fireEvent.change(search, { target: { value: "zzz-no-match" } });
    expect(screen.getByText("No activity matches this filter.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Export the log" })).toBeDisabled();
  });

  it("keeps turn fold state when search hides the turn's first entry", () => {
    setFeed([
      makeEntry(1, { action: "tactical.activate", subject: "105", step: "ACTIVATION" }),
      makeEntry(2, { action: "tactical.move", subject: "101", step: "MOVEMENT" }),
    ]);
    renderPanel();

    fireEvent.click(screen.getByRole("button", { name: "Sol's turn" }));
    expect(screen.getByRole("button", { name: "Sol's turn" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    fireEvent.change(screen.getByRole("searchbox", { name: "Search the log" }), {
      target: { value: "jord" },
    });
    expect(screen.getByRole("button", { name: "Sol's turn" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    expect(screen.queryByText(/moved/)).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Sol's turn" }));
    expect(screen.getByText(/moved/)).toBeInTheDocument();
    expect(screen.queryByText(/activated/)).toBeNull();
  });

  it("keeps repeated rounds independently foldable", () => {
    setFeed([
      makeEntry(1, {
        action: "round.start",
        round: 2,
        actor_id: null,
        turn_player: null,
        step: null,
        kind: "turn",
        subject: "2",
      }),
      makeEntry(2, {
        action: "round.start",
        round: 3,
        actor_id: null,
        turn_player: null,
        step: null,
        kind: "turn",
        subject: "3",
      }),
      makeEntry(3, {
        action: "tactical.end",
        round: 2,
        phase: "STATUS",
        actor_id: "p1",
        turn_player: null,
        step: null,
      }),
    ]);
    renderPanel();

    const roundTwo = screen.getAllByRole("button", { name: "Round 2" });
    expect(roundTwo).toHaveLength(2);
    fireEvent.click(roundTwo[0]);
    expect(roundTwo[0]).toHaveAttribute("aria-expanded", "false");
    expect(roundTwo[1]).toHaveAttribute("aria-expanded", "true");
    expect(screen.queryByText(/Round 2 begins/)).toBeNull();
    expect(screen.getByText(/finished the tactical action/)).toBeInTheDocument();
  });

  it("renders a legacy entry without turn/step fields as a loose phase line", () => {
    const legacy = makeEntry(1, { action: "tactical.activate", actor_id: "p1", subject: "105" });
    delete legacy.activity.turn_player;
    delete legacy.activity.step;
    setFeed([legacy]);
    renderPanel();

    expect(screen.getByRole("button", { name: "Round 1" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Action phase" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Sol's turn/ })).toBeNull();
    expect(screen.getByText(/activated/)).toBeInTheDocument();
  });

  it("disables Export when the visible log is empty", () => {
    renderPanel();
    expect(screen.getByRole("button", { name: "Export the log" })).toBeDisabled();
  });

  it("keeps the category and player filters, digest and undone marking working", () => {
    seatRef.current = { discordId: "p1" };
    setFeed([
      makeEntry(1, { action: "round.start", actor_id: "p1", turn_player: null, step: null, kind: "turn", subject: "1" }),
      makeEntry(2, { action: "tactical.activate", actor_id: "p2", turn_player: "p2", subject: "105" }),
    ]);
    renderPanel();

    expect(screen.getByText("1 entry since your last action")).toBeInTheDocument();

    const filterToolbar = screen.getByRole("toolbar", { name: "Filter by player" });
    fireEvent.click(within(filterToolbar).getByRole("button", { name: "Sol" }));
    expect(screen.queryByText(/activated/)).toBeNull();
    fireEvent.click(within(filterToolbar).getByRole("button", { name: "Sol" }));

    fireEvent.click(screen.getByRole("button", { name: /^Turns/ }));
    expect(screen.getByText(/Round 1 begins/)).toBeInTheDocument();
    expect(screen.queryByText(/activated/)).toBeNull();
  });

  it("does not re-describe unchanged rows while typing, and keeps filter counts correct", () => {
    setFeed([
      makeEntry(1, { action: "tactical.activate", subject: "105", actor_id: "p1", turn_player: "p1", step: "ACTIVATION" }),
      makeEntry(2, {
        action: "tech.research",
        subject: "gd",
        actor_id: "p1",
        turn_player: "p1",
        step: "ACTIVATION",
        kind: "misc",
      }),
      makeEntry(3, {
        action: "godmode.edit",
        actor_id: null,
        turn_player: null,
        step: null,
        kind: "godmode",
      }),
    ]);
    renderPanel();

    expect(screen.getByRole("button", { name: /^All 2$/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Moves 1$/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Progress 1$/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^God Mode 1$/ })).toBeInTheDocument();

    const describeSpy = vi.mocked(describeActivity);
    const callsAfterRender = describeSpy.mock.calls.length;
    expect(callsAfterRender).toBeGreaterThanOrEqual(2);

    fireEvent.change(screen.getByRole("searchbox", { name: "Search the log" }), {
      target: { value: "sol" },
    });
    expect(screen.getByText(/activated/)).toBeInTheDocument();
    expect(screen.getByText(/researched/)).toBeInTheDocument();
    expect(describeSpy.mock.calls.length).toBe(callsAfterRender);
    expect(screen.getByRole("button", { name: /^All 2$/ })).toBeInTheDocument();
  });

  it("marks undone rows past current_seq", () => {
    setFeed(
      [
        makeEntry(1, { action: "tactical.activate", actor_id: "p1", turn_player: "p1" }),
        makeEntry(2, {
          action: "tech.research",
          subject: "gd",
          actor_id: "p2",
          turn_player: "p2",
          step: null,
          kind: "misc",
        }),
      ],
      1,
    );
    renderPanel();
    const undoneLine = screen.getByText(/researched/);
    expect(undoneLine.closest("[data-undone]")).not.toBeNull();
    expect(screen.getByText(/activated/).closest("[data-undone]")).toBeNull();
  });

  it("treats a STATUS commit carrying turn/step as a loose line, not a turn", () => {
    setFeed([
      makeEntry(1, { action: "tactical.activate", phase: "ACTION", turn_player: "p1", step: "ACTIVATION" }),
      makeEntry(2, { action: "tactical.end", phase: "STATUS", turn_player: "p1", step: "ACTIVATION" }),
    ]);
    renderPanel();
    expect(screen.getByRole("button", { name: /Sol's turn/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Status phase/ })).toBeInTheDocument();
    const statusLine = screen.getByText(/finished the tactical action/);
    expect(statusLine.closest("[aria-label=\"Status phase\"]")).not.toBeNull();
  });

  it("draws each line as clean text plus sentence, with no kind icon and no faction avatar (T-0585, T-0876)", () => {
    setFeed([
      makeEntry(1, { action: "tactical.activate", subject: "105", actor_id: "p1" }, 1_000_000),
      makeEntry(2, { action: "tactical.end", subject: null, actor_id: "p2", turn_player: "p2", step: null }, 1_000_060),
    ]);
    renderPanel();

    for (const line of [screen.getByText(/activated/), screen.getByText(/finished the tactical action/)]) {
      const row = line.closest<HTMLElement>("[title]");
      expect(row).not.toBeNull();
      expect(within(row!).queryByRole("img")).toBeNull();
      expect(row!.querySelector("svg")).toBeNull();
    }
  });

  it("exports the visible log as activity-r<round>.txt, expanding folded groups and keeping private data out", async () => {
    const hidden = makeEntry(2, {
      action: "tech.research",
      subject: "gd",
      actor_id: "p2",
      turn_player: "p2",
      step: null,
      kind: "misc",
    });
    (hidden.activity as unknown as Record<string, unknown>).SECRET_CARD = "hand leak";
    setFeed([
      makeEntry(1, { action: "tactical.activate", subject: "105", actor_id: "p1" }),
      hidden,
      makeEntry(3, { action: "godmode.edit", actor_id: null, turn_player: null, step: null, kind: "godmode" }),
    ]);
    renderPanel();

    fireEvent.change(screen.getByRole("searchbox", { name: "Search the log" }), {
      target: { value: "gravity" },
    });
    // Fold the only matching turn; export must expand it anyway.
    fireEvent.click(screen.getByRole("button", { name: /Nekro's turn/ }));
    expect(screen.queryByText(/researched/)).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Export the log" }));
    expect(lastDownload).toBe("activity-r1.txt");
    expect(lastBlob).not.toBeNull();
    const text = await readBlobText(lastBlob!);
    expect(text).toContain("Nekro's turn");
    expect(text).toContain("Nekro researched Gravity Drive");
    expect(text).not.toContain("Mecatol Rex");
    expect(text).not.toContain("Manual correction");
    expect(text).not.toContain("hand leak");
    expect(text).not.toContain("SECRET_CARD");
    // The reader's fold state comes back after the temporary export expansion.
    expect(screen.getByRole("button", { name: /Nekro's turn/ })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
  });
});
