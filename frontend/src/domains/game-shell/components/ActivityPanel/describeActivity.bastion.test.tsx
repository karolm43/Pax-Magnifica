import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "bastion", color: "yellow", display_name: "Lyra", is_bot: false },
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

describe("describeActivity — the Last Bastion (RULES.md 62.27)", () => {
  it("galvanize tokens and The Icon's rally use full names, never raw ids", () => {
    const facts = renderFacts([
      { type: "galvanized", player_id: "p2", value: "cruiser", detail: "space", position: "102", delta: 1 },
      { type: "galvanized", player_id: "p1", value: "infantry", detail: "wellon", position: "102", delta: 3 },
      { type: "icon_rally", player_id: "p1", value: "101", detail: "103" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(3);
    expect(screen.getByText("System 102")).toBeTruthy();
    expect(screen.getByText("Wellon")).toBeTruthy();
    expect(screen.getByText("System 103")).toBeTruthy();
    expect(facts.every((f) => f.tone !== "bad")).toBe(true);
    expect(document.body.textContent).toMatch(/Cruiser/);
    expect(document.body.textContent).toMatch(/galvanized/);
    expect(document.body.textContent).not.toMatch(/\bcruiser\b galvanized/);
  });
});
