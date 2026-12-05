import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { getBreakthroughData } from "@/entities/lookup/breakthroughs";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "cabal", color: "red", display_name: "Vuil'raith", is_bot: false },
    p2: { faction: "sol", color: "blue", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function renderFacts(facts: Activity["facts"]) {
  const activity = {
    kind: "exploration",
    action: "expedition.breakthrough",
    actor_id: "p2",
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

describe("describeActivity — breakthrough unlock (T-0105)", () => {
  it("names the card the fact carries (hover shows the whole card)", () => {
    renderFacts([
      { type: "breakthrough_unlocked", player_id: "p1", value: "cabalbt" },
    ] as unknown as Activity["facts"]);
    const text = document.body.textContent ?? "";
    const card = getBreakthroughData("cabalbt");
    expect(card).toBeDefined();
    // displayName is two lines ("Al'Raith\nIx Ianovar") — collapse whitespace for the match.
    expect(text.replace(/\s+/g, " ")).toContain(`unlocked ${card?.displayName?.replace(/\s+/g, " ")}`);
  });

  it("keeps the old generic line for entries without an id (old saves)", () => {
    renderFacts([{ type: "breakthrough_unlocked", player_id: "p1" }] as unknown as Activity["facts"]);
    const text = document.body.textContent ?? "";
    expect(text).toContain("unlocked their breakthrough");
    expect(text).not.toContain("Al'Raith");
  });
});
