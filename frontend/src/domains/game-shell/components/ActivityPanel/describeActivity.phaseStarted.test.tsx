import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext, type DescribedFact } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "blue", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function renderFacts(facts: Activity["facts"]): DescribedFact[] {
  const entry = {
    kind: "turn",
    action: "turn.end",
    actor_id: "p1",
    target_id: null,
    subject: null,
    detail: null,
    round: 3,
    phase: "status",
    facts,
  } as Activity;
  const described = describeActivity(entry, ctx);
  render(<>{described.facts.map((f) => <div key={f.key}>{f.text}</div>)}</>);
  return described.facts;
}

describe("describeActivity — an automatic phase advance (T-0276)", () => {
  it("says '<Phase> phase begins' for a plain transition", () => {
    const facts = renderFacts([
      { type: "phase_started", player_id: null, value: "STATUS", detail: null },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText("Status phase begins")).toBeTruthy();
  });

  it("says 'Round N begins' when the round changed too", () => {
    renderFacts([
      { type: "phase_started", player_id: null, value: "STRATEGY", detail: "3" },
    ] as Activity["facts"]);
    expect(screen.getByText("Round 3 begins")).toBeTruthy();
    expect(screen.queryByText(/Strategy phase begins/)).toBeNull();
  });
});
