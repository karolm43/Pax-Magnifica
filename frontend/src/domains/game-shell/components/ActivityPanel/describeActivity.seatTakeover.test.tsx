import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

// T-0840 (R65.10): the disconnect hand-over speaks in plain words in the feed.
const ctx: ActivityContext = {
  players: {
    p2: { faction: "arborec", color: "green", display_name: "Green", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function entry(action: Activity["action"]): Activity {
  return {
    kind: "turn",
    action,
    actor_id: "p2",
    target_id: null,
    subject: null,
    detail: null,
    round: 1,
    phase: "action",
    facts: [],
  };
}

function headlineText(action: Activity["action"]): string {
  render(<h1 data-testid="headline">{describeActivity(entry(action), ctx).headline}</h1>);
  return screen.getByTestId("headline").textContent ?? "";
}

describe("describeActivity — seat hand-over headlines (T-0840)", () => {
  it("names the bot cover", () => {
    expect(headlineText("seat_covered_by_bot")).toBe(
      "Green is disconnected, so a bot is playing their seat",
    );
  });

  it("names the return", () => {
    expect(headlineText("seat_returned")).toBe(
      "Green is back and playing their own seat again",
    );
  });
});
