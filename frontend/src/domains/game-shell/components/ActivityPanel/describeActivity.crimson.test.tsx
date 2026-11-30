import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "crimson", color: "yellow", display_name: "Lyra", is_bot: false },
    p2: { faction: "sol", color: "red", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function renderFacts(facts: Activity["facts"]) {
  const activity = {
    kind: "combat",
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

describe("describeActivity — the Crimson Rebellion (RULES.md 62.28)", () => {
  it("describes breaches, Sundered, the swap and Sever with system names", () => {
    const facts = renderFacts([
      { type: "breach_placed", value: "inactive", position: "101", delta: 2 },
      { type: "breach_flipped", value: "active", position: "102", delta: 1 },
      { type: "breach_removed", value: "active", position: "103", delta: 1 },
      { type: "sundered", player_id: "p2", position: "tr", delta: 1 },
      { type: "crimson_swap", player_id: "p2", value: "104", detail: "105" },
      { type: "faction_token", player_id: "p1", value: "severed", detail: "space", position: "106" },
    ] as unknown as Activity["facts"]);
    expect(facts).toHaveLength(6);
    const text = document.body.textContent ?? "";
    expect(text).toMatch(/2 inactive breaches placed in System 101/);
    expect(text).toMatch(/1 breach in System 102 became active/);
    expect(text).toMatch(/1 active breach removed from System 103/);
    expect(text).toMatch(/1 unit destroyed by Sundered in System tr/);
    expect(text).toMatch(/swapped ships between System 104 and System 105/);
    expect(text).toMatch(/Sever token placed in System 106/);
    expect(text).not.toMatch(/breach_|crimson_swap|severed/);
  });

  it("a move through a breach is not a move through a wormhole", () => {
    renderFacts([
      { type: "move_route", player_id: "p1", route: ["101", "102"], hops: ["breach"] },
    ] as unknown as Activity["facts"]);
    expect(document.body.textContent).toMatch(/through a breach/);
    expect(document.body.textContent).not.toMatch(/wormhole/);
  });
});
