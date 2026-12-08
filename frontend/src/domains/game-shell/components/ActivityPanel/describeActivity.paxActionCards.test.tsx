import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "red", display_name: "Jace", is_bot: false },
    p2: { faction: "arborec", color: "green", display_name: "Arborec", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function activity(facts: Activity["facts"], actor = "p1"): Activity {
  return {
    kind: "misc",
    action: "action_card",
    actor_id: actor,
    target_id: null,
    subject: null,
    detail: null,
    round: 1,
    phase: "action",
    facts,
  } as Activity;
}

function renderFacts(facts: Activity["facts"]) {
  const described = describeActivity(activity(facts), ctx);
  render(<>{described.facts.map((f) => <div key={f.key}>{f.text}</div>)}</>);
  return described.facts;
}

describe("describeActivity — PAX action cards (T-0204)", () => {
  it("names the planet a card exhausted and its owner", () => {
    const facts = renderFacts([
      { type: "planet_exhausted", player_id: "p2", value: "mr" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/exhausted/)).toHaveTextContent(/exhausted Mecatol Rex/);
    expect(screen.getByText(/exhausted/)).toHaveTextContent(/Arborec/);
  });

  it("names the player the card treats as the top voter", () => {
    const facts = renderFacts([
      { type: "role_declared", player_id: "p1", value: "proponent", detail: "for" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/treated as/)).toHaveTextContent(
      /is treated as the player who cast the most votes for For/,
    );
    expect(screen.getByText(/treated as/)).not.toHaveTextContent(/Proponent/);
  });
});
