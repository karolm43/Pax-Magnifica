import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext, type DescribedFact } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "naaz", color: "green", display_name: "Rokha", is_bot: false },
    p2: { faction: "sol", color: "blue", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function renderFacts(facts: Activity["facts"]): DescribedFact[] {
  const entry = {
    kind: "misc",
    action: "update",
    actor_id: "p1",
    target_id: null,
    subject: null,
    detail: null,
    round: 1,
    phase: "agenda",
    facts,
  } as Activity;
  const described = describeActivity(entry, ctx);
  render(<>{described.facts.map((f) => <div key={f.key}>{f.text}</div>)}</>);
  return described.facts;
}

describe("describeActivity — a lapsed mandatory offer (T-0268)", () => {
  it("one plain line: the component and the reason", () => {
    const facts = renderFacts([
      {
        type: "offer_lapsed",
        player_id: "p1",
        value: "agendas:rearmament",
        detail: "its condition no longer holds",
      },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/lapsed/)).toBeTruthy();
    expect(screen.getByText(/its condition no longer holds/)).toBeTruthy();
    expect(screen.queryByText(/used/)).toBeNull(); // never an ability use
  });

  it("names the player whose offer went away, not the actor", () => {
    renderFacts([
      {
        type: "offer_lapsed",
        player_id: "p2",
        value: "units:naalu_mech_te",
        detail: "no legal answer is left",
      },
    ] as Activity["facts"]);
    expect(screen.getByText(/Jace/)).toBeTruthy();
    expect(screen.getByText(/no legal answer is left/)).toBeTruthy();
  });
});
