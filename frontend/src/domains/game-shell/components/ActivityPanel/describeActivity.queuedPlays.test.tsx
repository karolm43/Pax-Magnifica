import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext, type DescribedFact } from "./describeActivity";

// T-0353 attempt 2/blocker 5: a play QUEUED during a protective pause names itself in the
// feed only when it RESOLVES (the ``queued_played`` fact, detail = queue kind).
const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "blue", display_name: "Jace", is_bot: false },
    p2: { faction: "xxcha", color: "red", display_name: "Rhea", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function renderFacts(facts: Activity["facts"]): DescribedFact[] {
  const entry = {
    kind: "turn",
    action: "reactions.passed",
    actor_id: null,
    target_id: null,
    subject: null,
    detail: null,
    round: 3,
    phase: "agenda",
    facts,
  } as Activity;
  const described = describeActivity(entry, ctx);
  const text = render(<>{described.facts.map((f) => <div key={f.key}>{f.text}</div>)}</>);
  void text;
  return described.facts;
}

describe("describeActivity — a queued play resolves (T-0353)", () => {
  it("names a resolved promissory note as played, with its name", () => {
    const facts = renderFacts([
      { type: "queued_played", player_id: "p2", value: "favor", detail: "promissory" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/played note/)).toBeTruthy();
    expect(screen.getByText(/Political Favor/)).toBeTruthy();
  });

  it("names a resolved faction component (Quash), without printing its raw id", () => {
    const facts = renderFacts([
      { type: "queued_played", player_id: "p2", value: "ability:quash", detail: "component" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    const rendered = screen.getByText(/used/).textContent ?? "";
    expect(rendered).toContain("used");
    expect(rendered).not.toContain("ability:quash");
    expect(screen.getByText(/Quash/)).toBeTruthy();
  });

  it("does not say an action card twice when its discard fact is present", () => {
    const facts = renderFacts([
      { type: "queued_played", player_id: "p1", value: "mb1", detail: "action_card" },
      { type: "action_card", player_id: "p1", value: "mb1", detail: null },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/played/)).toBeTruthy();
  });

  it("names a resolved action card held for Sabotage (no discard fact yet)", () => {
    const facts = renderFacts([
      { type: "queued_played", player_id: "p1", value: "mb1", detail: "action_card" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/played/)).toBeTruthy();
  });
});
