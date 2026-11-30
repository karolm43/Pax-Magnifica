import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "ralnel", color: "green", display_name: "Nel", is_bot: false },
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

describe("describeActivity — the Ral Nel Consortium (RULES.md 62.29)", () => {
  it("describes Survival Instinct, landings, Last Dispatch and Data Skimmer", () => {
    const facts = renderFacts([
      { type: "survival_instinct", player_id: "p1", value: "102", detail: "103", delta: 2 },
      { type: "structures_landed", player_id: "p1", value: "vefutii", detail: "space", position: "102", delta: 1 },
      { type: "structures_landed", player_id: "p2", value: "vefutii", detail: "101", position: "102", delta: 2 },
      { type: "last_dispatch", player_id: "p1", value: "cruiser", detail: "p2", position: "104" },
      { type: "skimmed", player_id: "p1", value: "sabo1", detail: "p2" },
    ] as unknown as Activity["facts"]);
    expect(facts).toHaveLength(5);
    const text = document.body.textContent ?? "";
    expect(text).toMatch(/Survival Instinct: 2 ships moved from System 103 into System 102/);
    expect(text).toMatch(/1 structure placed onto .* from its space area/);
    expect(text).toMatch(/2 structures placed onto .* from System 101/);
    expect(text).toMatch(/Last Dispatch destroyed .* in System 104/);
    expect(text).toMatch(/went onto Data Skimmer/);
    expect(text).not.toMatch(/survival_instinct|structures_landed|last_dispatch|skimmed/);
  });
});
