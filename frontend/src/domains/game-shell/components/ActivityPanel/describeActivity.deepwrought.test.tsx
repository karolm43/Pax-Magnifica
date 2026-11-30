import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "deepwrought", color: "teal", display_name: "Zern", is_bot: false },
    p2: { faction: "sol", color: "red", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function renderFacts(facts: Activity["facts"]) {
  const activity = {
    kind: "tactical",
    action: "offer.accept",
    actor_id: "p1",
    target_id: null,
    subject: null,
    detail: null,
    round: 2,
    phase: "action",
    facts,
  } as Activity;
  const described = describeActivity(activity, ctx);
  render(<>{described.facts.map((f) => <div key={f.key}>{f.text}</div>)}</>);
  return described.facts;
}

describe("describeActivity — the Deepwrought (RULES.md 62.26)", () => {
  it("ocean cards, coexistence and the Eanautic dive use names, never raw ids", () => {
    const facts = renderFacts([
      { type: "ocean_card", player_id: "p1", value: "ocean1", detail: "gained" },
      { type: "ocean_card", player_id: "p1", value: "ocean2", detail: "discarded" },
      { type: "coexisting", player_id: "p1", value: "wellon", position: "102" },
      { type: "eanautic_dive", player_id: "p1", value: "102", detail: "101" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(4);
    expect(screen.getByText("Coral Reef")).toBeTruthy();
    expect(screen.getByText("Lost Fleet")).toBeTruthy();
    expect(screen.getByText("Wellon")).toBeTruthy();
    expect(screen.getByText("System 101")).toBeTruthy();
  });
});
