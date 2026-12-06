import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: { p1: { faction: "sol", color: "red", display_name: "Sol", is_bot: false } },
  systemName: (pos) => pos,
  systemHint: () => "",
};

function activity(facts: Activity["facts"]): Activity {
  return {
    kind: "misc",
    action: "agenda:confirm",
    actor_id: null,
    target_id: null,
    subject: null,
    detail: null,
    round: 3,
    phase: "agenda",
    facts,
  } as Activity;
}

function renderFacts(facts: Activity["facts"]) {
  const described = describeActivity(activity(facts), ctx);
  render(<>{described.facts.map((f) => <div key={f.key}>{f.text}</div>)}</>);
}

describe("describeActivity — PAX agenda batch (T-0123)", () => {
  it("an agenda attached to Mecatol Rex names the card, not an exploration card", () => {
    renderFacts([
      { type: "attached", player_id: null, value: "artifact", detail: "mr" },
    ] as Activity["facts"]);
    expect(screen.getByText(/Ixthian Artifact/)).toBeTruthy();
    expect(screen.getByText(/Mecatol Rex/)).toBeTruthy();
    expect(screen.queryByText(/exploration card/i)).toBeNull();
  });
});
