import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "argent", color: "red", display_name: "Argent", is_bot: false },
    p2: { faction: "sol", color: "blue", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function activity(facts: Activity["facts"]): Activity {
  return {
    kind: "combat",
    action: "combat.losses",
    actor_id: "p1",
    target_id: "p2",
    subject: null,
    detail: "102",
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

describe("describeActivity — PAX Trrakan remote unit abilities (T-0235)", () => {
  it("names the source system of a remote ability use", () => {
    const facts = renderFacts([
      {
        type: "ability_used",
        player_id: "p1",
        value: "leaders:argentcommander",
        detail: "ANTI-FIGHTER BARRAGE",
        position: "102",
        source_position: "103",
      },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/ANTI-FIGHTER BARRAGE/)).toHaveTextContent(
      /ANTI-FIGHTER BARRAGE from System 103/,
    );
  });

  it("keeps the old wording for a local use (no source system)", () => {
    const facts = renderFacts([
      {
        type: "ability_used",
        player_id: "p1",
        value: "leaders:argentcommander",
        detail: "BOMBARDMENT",
        position: "102",
      },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/BOMBARDMENT/)).not.toHaveTextContent(/from System/);
  });
});
