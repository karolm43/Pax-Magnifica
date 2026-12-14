import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext, type DescribedFact } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "blue", display_name: "Jace", is_bot: false },
    p2: { faction: "hacan", color: "yellow", display_name: "Mira", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function renderFacts(facts: Activity["facts"]): DescribedFact[] {
  const entry = {
    kind: "combat",
    action: "combat.end",
    actor_id: "p1",
    target_id: "p2",
    subject: "space",
    detail: "101",
    round: 2,
    phase: "action",
    facts,
  } as Activity;
  const described = describeActivity(entry, ctx);
  render(<>{described.facts.map((f) => <div key={f.key}>{f.text}</div>)}</>);
  return described.facts;
}

describe("describeActivity — a retreat-ended draw (T-0561)", () => {
  it("names who withdrew and to which system", () => {
    const facts = renderFacts([
      { type: "battle_result", player_id: null, value: null, detail: "draw", delta: 2 },
      { type: "battle_retreat", player_id: "p1", value: "102", detail: null },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(2);
    expect(document.body.textContent).toContain("Jace");
    expect(document.body.textContent).toContain("withdrew to System 102");
    expect(screen.queryByText(/102/)).toBeTruthy();
  });
});
