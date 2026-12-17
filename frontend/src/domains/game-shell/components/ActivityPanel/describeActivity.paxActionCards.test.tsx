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

function activity(
  facts: Activity["facts"],
  actor = "p1",
  action = "action_card",
): Activity {
  return {
    kind: "misc",
    action,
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

  it("describes Hack Election moving a voter's votes to another outcome (T-0651)", () => {
    const facts = [
      { type: "votes_moved", player_id: "p2", value: "against", detail: "for", delta: 5 },
      { type: "action_card", player_id: "p1", value: "hack" },
    ] as Activity["facts"];
    const described = describeActivity(activity(facts, "p1", "update"), ctx);
    render(
      <>
        <div data-testid="headline">{described.headline}</div>
        {described.facts.map((f) => (
          <div key={f.key}>{f.text}</div>
        ))}
      </>,
    );
    const moved = screen.getAllByText(/moved all 5 of/);
    expect(moved.length).toBeGreaterThan(0);
    for (const node of moved) {
      expect(node).toHaveTextContent(
        /Jace moved all 5 of Arborec's votes from For to Against/,
      );
    }
  });

  it("describes Overrule performing a strategy card ability (T-0651)", () => {
    const facts = renderFacts([
      { type: "overrule_performed", player_id: "p1", value: "5", detail: "secondary" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/performed the secondary ability/)).toHaveTextContent(
      /performed the secondary ability of Trade/,
    );
  });

  it("describes Lucky Shot's destroyed unit (T-0652)", () => {
    const facts = renderFacts([
      { type: "action_card", player_id: "p1", value: "lucky" },
      { type: "units", player_id: "p2", value: "cruiser", delta: -1 },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(2);
    expect(screen.getByText(/-1 Cruiser/)).toHaveTextContent(/Arborec: -1 Cruiser/);
  });

  it("describes Ancient Burial Sites' exhausted planets (T-0652)", () => {
    const facts = renderFacts([
      { type: "action_card", player_id: "p1", value: "abs" },
      { type: "planet_exhausted", player_id: "p2", value: "mr" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(2);
    expect(screen.getByText(/exhausted/)).toHaveTextContent(
      /Arborec: exhausted Mecatol Rex/,
    );
  });
});
