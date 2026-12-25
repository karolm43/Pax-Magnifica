import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Activity, ActivityEntry } from "@/api/useBoardEditor";
import type { ActivityContext } from "@/domains/game-shell/components/ActivityPanel/describeActivity";
import { describeActivity } from "@/domains/game-shell/components/ActivityPanel/describeActivity";
import { Log } from "./Log";

const harness = vi.hoisted(() => ({
  feed: {
    entries: [] as ActivityEntry[],
    players: {
      p1: { faction: "sol", color: "red", display_name: "Red", is_bot: false },
      p2: { faction: "hacan", color: "blue", display_name: "Blue", is_bot: false },
    },
  },
  ctx: {
    players: {
      p1: { faction: "sol", color: "red", display_name: "Red", is_bot: false },
      p2: { faction: "hacan", color: "blue", display_name: "Blue", is_bot: false },
    },
    systemName: (pos: string) => (pos === "101" ? "Lodor" : pos),
    systemHint: () => "",
  } as ActivityContext,
}));

vi.mock("@/api/useBoardEditor", () => ({ useActivityFeed: () => ({ data: harness.feed }) }));
vi.mock("@/domains/game-shell/components/ActivityPanel", () => ({ EventsHub: () => null }));
vi.mock("@/domains/game-shell/components/ActivityPanel/describeActivity", async (importOriginal) => {
  const actual = await importOriginal<
    typeof import("@/domains/game-shell/components/ActivityPanel/describeActivity")
  >();
  return { ...actual, describeActivity: vi.fn(actual.describeActivity) };
});
vi.mock("@/domains/game-shell/components/ActivityPanel/useActivityContext", () => ({
  useActivityContext: () => harness.ctx,
}));
vi.mock("@/domains/game-shell/components/ActivityPanel/useActivityUnread", () => ({
  useActivityUnread: (open: boolean) => (open ? 0 : 3),
}));

const panel = () => screen.getByRole("region", { name: "Activity", hidden: true });

const entry = (seq: number, activity: Partial<Activity>): ActivityEntry => ({
  seq,
  is_current: true,
  created_at: null,
  activity: {
    kind: "combat",
    action: "invasion.establish",
    actor_id: "p1",
    target_id: null,
    subject: "lodor",
    detail: "101",
    round: 1,
    phase: "ACTION",
    facts: [],
    ...activity,
  } as Activity,
});

const fact = (type: string, over: Record<string, unknown> = {}) =>
  ({ type, player_id: "p1", value: null, detail: null, delta: null, ...over }) as unknown as Activity["facts"][number];

beforeEach(() => {
  harness.feed.entries = [];
  localStorage.clear();
  vi.mocked(describeActivity).mockClear();
});

afterEach(() => {
  vi.mocked(describeActivity).mockClear();
});

describe("Activity folding to the edge", () => {
  it("leaves a tab with the unread count, moves the focus to it and back, and remembers the choice", async () => {
    render(<Log busy={false} />);
    expect(panel()).not.toHaveAttribute("inert");
    fireEvent.click(screen.getByRole("button", { name: "Fold Activity" }));
    const tab = screen.getByRole("button", { name: /Activity.*3 new/ });
    expect(panel()).toHaveAttribute("inert");
    await waitFor(() => expect(tab).toHaveFocus());
    expect(localStorage.getItem("ti4_fold_log")).toBe("true");
    fireEvent.click(tab);
    expect(panel()).not.toHaveAttribute("inert");
    await waitFor(() => expect(screen.getByRole("button", { name: "Fold Activity" })).toHaveFocus());
    expect(localStorage.getItem("ti4_fold_log")).toBe("false");
  });

  it("steps aside for a tactical action without changing the stored choice", () => {
    const { rerender } = render(<Log busy={false} />);
    rerender(<Log busy />);
    expect(panel()).toHaveAttribute("inert");
    fireEvent.click(screen.getByRole("button", { name: /Activity.*3 new/ }));
    expect(panel()).not.toHaveAttribute("inert");
    expect(localStorage.getItem("ti4_fold_log")).not.toBe("true");
    rerender(<Log busy={false} />);
    expect(panel()).not.toHaveAttribute("inert");
  });
});

describe("Activity in one look (T-0909)", () => {
  const line = (activity: Partial<Activity>) => {
    harness.feed.entries = [entry(1, activity)];
    const { unmount } = render(<Log busy={false} />);
    const shown = screen.getByRole("log").firstElementChild as HTMLElement;
    const emblem = shown.querySelector("img[alt]:not([title] img)")?.getAttribute("src") ?? null;
    const quiet = shown.hasAttribute("data-quiet");
    unmount();
    return { emblem, quiet };
  };

  it("the emblem is the player who acted; for a note, the player it is about", () => {
    const sol = line({}).emblem;
    const hacan = line({ actor_id: "p2" }).emblem;
    expect(sol).toMatch(/sol/i);
    expect(hacan).toMatch(/hacan/i);
    const note = (...players: (string | null)[]) =>
      line({ action: "update", facts: players.map((player_id) => fact("action_card_discarded", { value: "dh1", player_id })) }).emblem;
    expect(note("p2")).toBe(hacan); // in the turn of p1
    expect(note("p1", "p2")).toBeNull();
    expect(note(null)).toBeNull();
  });

  it("passes are quiet, a used secondary and an entry with news are not", () => {
    const secondary = { kind: "strategy", action: "strategy.secondary", subject: "5" } as const;
    expect(line({ ...secondary, detail: "pass" }).quiet).toBe(true);
    expect(line({ ...secondary, detail: "exec" }).quiet).toBe(false);
    expect(line({ kind: "tactical", action: "tactical.end", subject: null, detail: null }).quiet).toBe(true);
    const news = [fact("relic", { value: "shard" })];
    expect(line({ kind: "tactical", action: "tactical.end", subject: null, detail: null, facts: news }).quiet).toBe(false);
  });
});

describe("Activity beside the map (T-0926)", () => {
  const newsLines = () => {
    const block = screen.getByRole("log").firstElementChild;
    return Array.from(block?.children ?? []).slice(1).map((line) => line.textContent ?? "");
  };

  it("an invasion entry says every explored planet with its card, kept fragment and attachment", async () => {
    const user = userEvent.setup();
    harness.feed.entries = [
      entry(1, {
        facts: [
          fact("explore_card", { value: "crf1", detail: "cultural", planet: "corneeq", position: "33" }),
          fact("card_revealed", { value: "crf1", detail: "drawn", planet: "corneeq", position: "33" }),
          fact("relic_fragment", { value: "crf1" }),
          fact("explore_card", { value: "aw1", detail: "industrial", planet: "resculon", position: "33" }),
          fact("card_revealed", { value: "aw1", detail: "drawn", planet: "resculon", position: "33" }),
          fact("attached", { value: "artifact", detail: "resculon" }),
        ],
      }),
    ];
    render(<Log busy={false} />);
    const lines = newsLines();
    // One line per explored planet; the three facts of one card are one sentence.
    expect(lines).toHaveLength(2);
    expect(lines[0]).toContain("revealed Cultural Relic Fragment on Corneeq (Cultural)");
    expect(lines[0]).toContain("kept fragment");
    expect(lines[0].match(/Cultural Relic Fragment/g)).toHaveLength(1);
    expect(lines[1]).toContain("revealed Abandoned Warehouses on Resculon (Industrial)");
    expect(lines[1]).toContain("Ixthian Artifact attached to Resculon");
    expect(lines[1].match(/Abandoned Warehouses/g)).toHaveLength(1);
    // The card text on hover.
    await user.hover(screen.getAllByText("Cultural Relic Fragment")[0]);
    expect(await screen.findByText(/Purge 3 of your cultural relic fragments/)).toBeTruthy();
  });

  it("an explored card that attached to its planet is still one line", () => {
    harness.feed.entries = [
      entry(1, {
        facts: [
          fact("explore_card", { value: "ds", detail: "cultural", planet: "lodor", position: "33" }),
          fact("card_revealed", { value: "ds", detail: "drawn", planet: "lodor", position: "33" }),
          fact("attached", { value: "ds", detail: "lodor" }),
        ],
      }),
    ];
    render(<Log busy={false} />);
    const lines = newsLines();
    expect(lines).toHaveLength(1);
    expect(lines[0]).toContain("revealed Dyson Sphere on Lodor (Cultural) — attached");
    expect(lines[0].match(/Dyson Sphere/g)).toHaveLength(1);
  });

  it("under an explore.resolve headline the short line says only what the headline does not", () => {
    harness.feed.entries = [
      entry(1, {
        kind: "exploration",
        action: "explore.resolve",
        subject: "crf1",
        detail: "Gained 1 relic fragment.",
        facts: [
          fact("explore_card", { value: "crf1", detail: "cultural", planet: "corneeq", position: "33" }),
          fact("card_revealed", { value: "crf1", detail: "drawn", planet: "corneeq", position: "33" }),
          fact("relic_fragment", { value: "crf1" }),
        ],
      }),
    ];
    const { container } = render(<Log busy={false} />);
    const headline = screen.getByRole("log").firstElementChild?.firstElementChild;
    expect(headline?.textContent).toContain("Cultural Relic Fragment");
    expect(headline?.textContent).toContain("Corneeq");
    const lines = newsLines();
    expect(lines).toHaveLength(1);
    expect(lines[0]).toBe("kept fragment");
    expect(container.textContent?.match(/Corneeq/g)).toHaveLength(1);
  });

  it("an old entry whose explore_card has no planet is grouped with its card_revealed into one line", () => {
    harness.feed.entries = [
      entry(1, {
        facts: [
          // Stored before T-0926: the reveal facts disagree about carrying the place.
          fact("explore_card", { value: "crf1", detail: "cultural" }),
          fact("card_revealed", { value: "crf1", detail: "drawn", planet: "corneeq", position: "33" }),
        ],
      }),
    ];
    render(<Log busy={false} />);
    const lines = newsLines();
    expect(lines).toHaveLength(1);
    expect(lines[0]).toContain("revealed Cultural Relic Fragment on Corneeq (Cultural)");
    expect(lines[0].match(/Cultural Relic Fragment/g)).toHaveLength(1);
  });

  /** The two reveal facts of one explored planet. */
  const explored = (value: string, planet: string) => [
    fact("explore_card", { value, detail: "cultural", planet, position: "33" }),
    fact("card_revealed", { value, detail: "drawn", planet, position: "33" }),
  ];

  it("two planets that drew the same card are two lines, each with its planet and fate", () => {
    harness.feed.entries = [
      entry(1, {
        facts: [
          ...explored("crf1", "corneeq"),
          ...explored("crf1", "resculon"),
          fact("relic_fragment", { value: "crf1" }),
          fact("relic_fragment", { value: "crf1" }),
        ],
      }),
    ];
    render(<Log busy={false} />);
    expect(newsLines()).toEqual([
      "revealed Cultural Relic Fragment on Corneeq (Cultural) — kept fragment",
      "revealed Cultural Relic Fragment on Resculon (Cultural) — kept fragment",
    ]);
  });

  it("the same card with a different fate on each planet keeps every fate on its own line", () => {
    harness.feed.entries = [
      entry(1, {
        facts: [
          ...explored("ds", "corneeq"),
          ...explored("ds", "resculon"),
          fact("attached", { value: "ds", detail: "corneeq" }),
        ],
      }),
    ];
    render(<Log busy={false} />);
    expect(newsLines()).toEqual([
      "revealed Dyson Sphere on Corneeq (Cultural) — attached",
      "revealed Dyson Sphere on Resculon (Cultural)",
    ]);
  });

  it("an old entry with the same card on two planets is still one line per planet", () => {
    harness.feed.entries = [
      entry(1, {
        facts: [
          fact("explore_card", { value: "ds", detail: "cultural" }),
          fact("card_revealed", { value: "ds", detail: "drawn", planet: "corneeq", position: "33" }),
          fact("explore_card", { value: "ds", detail: "cultural" }),
          fact("card_revealed", { value: "ds", detail: "drawn", planet: "resculon", position: "33" }),
        ],
      }),
    ];
    render(<Log busy={false} />);
    expect(newsLines()).toEqual([
      "revealed Dyson Sphere on Corneeq (Cultural)",
      "revealed Dyson Sphere on Resculon (Cultural)",
    ]);
  });

  // The headline names one planet (the last outcome's); the other one keeps its own line.
  it.each([
    ["explore.resolve", "Attached."],
    ["explore.draw", "resculon"],
  ] as const)("under an %s headline the other planet with the same card keeps its line", (action, detail) => {
    harness.feed.entries = [
      entry(1, {
        kind: "exploration",
        action,
        subject: "ds",
        detail,
        facts: [
          ...explored("ds", "corneeq"),
          ...explored("ds", "resculon"),
          fact("attached", { value: "ds", detail: "corneeq" }),
        ],
      }),
    ];
    render(<Log busy={false} />);
    const headline = screen.getByRole("log").firstElementChild?.firstElementChild;
    expect(headline?.textContent).toContain("Resculon");
    expect(headline?.textContent).not.toContain("Corneeq");
    expect(newsLines()).toEqual(["revealed Dyson Sphere on Corneeq (Cultural) — attached"]);
  });

  it("an entry headed by its first explored card names that planet and leaves no blank line", () => {
    harness.feed.entries = [
      entry(1, {
        action: "update",
        subject: null,
        detail: null,
        facts: [...explored("ds", "corneeq"), ...explored("ds", "resculon")],
      }),
    ];
    render(<Log busy={false} />);
    const headline = screen.getByRole("log").firstElementChild?.firstElementChild;
    expect(headline?.textContent).toContain("Corneeq");
    expect(newsLines()).toEqual(["revealed Dyson Sphere on Resculon (Cultural)"]);
  });

  it("does not describe old entries again when a new entry arrives", () => {
    const first = entry(1, { action: "tactical.activate", kind: "tactical", subject: "101", facts: [] });
    const second = entry(2, { action: "update", facts: [fact("tech", { value: "gd" })] });
    harness.feed.entries = [first];
    const { rerender } = render(<Log busy={false} />);
    expect(describeActivity).toHaveBeenCalledTimes(1);
    vi.mocked(describeActivity).mockClear();
    harness.feed.entries = [first, second];
    rerender(<Log busy={false} />);
    expect(vi.mocked(describeActivity).mock.calls.some(([activity]) => activity === first.activity)).toBe(
      false,
    );
    expect(vi.mocked(describeActivity).mock.calls.some(([activity]) => activity === second.activity)).toBe(
      true,
    );
  });

  it("hides facts the headline already says", () => {
    harness.feed.entries = [
      entry(1, {
        kind: "tactical",
        action: "tactical.produce",
        subject: "101",
        facts: [fact("units", { value: "infantry", delta: 2, player_id: "p1" })],
      }),
    ];
    render(<Log busy={false} />);
    const text = panel().textContent ?? "";
    expect(text.match(/infantry/gi)?.length).toBe(1);
  });
});
