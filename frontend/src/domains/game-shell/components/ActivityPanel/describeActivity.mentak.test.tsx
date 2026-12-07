import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "mentak", color: "red", display_name: "Ipswitch", is_bot: false },
    p2: { faction: "sol", color: "blue", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function activity(facts: Activity["facts"]): Activity {
  return {
    kind: "combat",
    action: "combat.round",
    actor_id: "p1",
    target_id: "p2",
    subject: null,
    detail: null,
    round: 3,
    phase: "action",
    facts,
  } as Activity;
}

function renderFacts(facts: Activity["facts"]) {
  const described = describeActivity(activity(facts), ctx);
  render(<>{described.facts.map((f) => <div key={f.key}>{f.text}</div>)}</>);
  return document.body.textContent ?? "";
}

describe("describeActivity — the Mentak Coalition (RULES.md 62.8)", () => {
  it("Sleeper Cell's placement note lists the ships the batch took (T-0172)", () => {
    const text = renderFacts([
      {
        type: "ability_used",
        player_id: "p1",
        value: "leaders:mentakhero",
        detail: "Sleeper Cell: ships taken",
        position: "105",
        delta: null,
        victim: "p2",
        units: { destroyer: 2, cruiser: 1 },
        lost: { destroyer: 2, cruiser: 1 },
      },
    ] as Activity["facts"]);
    expect(text).toMatch(/Ipswitch, Loose Cannon/);
    expect(text).toMatch(/Sleeper Cell: ships taken \(2 Destroyer, 1 Cruiser\)/);
  });

  it("an old note without `units` keeps the plain line", () => {
    const text = renderFacts([
      { type: "ability_used", player_id: "p1", value: "leaders:mentakhero", detail: "Sleeper Cell", delta: null },
    ] as Activity["facts"]);
    expect(text).toMatch(/Sleeper Cell/);
    expect(text).not.toMatch(/\(/);
  });
});
