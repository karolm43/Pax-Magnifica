import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "keleresx", color: "red", display_name: "Odlynn", is_bot: false },
    p2: { faction: "sol", color: "blue", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function activity(facts: Activity["facts"]): Activity {
  return {
    kind: "tactical",
    action: "component.use",
    actor_id: "p1",
    target_id: null,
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
  return described.facts;
}

describe("describeActivity — the Council Keleres (RULES.md 62.25)", () => {
  it("Executive Order: the agenda voted on now, by its full name", () => {
    const facts = renderFacts([
      { type: "executive_agenda", player_id: "p1", value: "mutiny" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText("Executive Order")).toBeTruthy();
    expect(screen.getByText("Mutiny")).toBeTruthy();
  });

  it("Law's Order and Xander are named from the data, never raw ids", () => {
    renderFacts([
      { type: "laws_blanked", player_id: "p1", value: "abilities:laws_order" },
      { type: "commodities_as_tg", player_id: "p2", value: "leaders:keleresagent:commodities" },
    ] as Activity["facts"]);
    expect(screen.getByText("Law's Order")).toBeTruthy();
    expect(screen.getByText(/every law is blank until the end of this turn/)).toBeTruthy();
    expect(screen.getByText("Xander Alexin Victori III")).toBeTruthy();
    expect(screen.queryByText(/laws_order|keleresagent/)).toBeNull();
  });

  it("the Keleres Rider promissory note is a rider with its card name", () => {
    renderFacts([
      { type: "rider", player_id: "p2", value: "riderx", detail: "for" },
    ] as Activity["facts"]);
    expect(screen.getByText("Keleres Rider")).toBeTruthy();
  });

  it("hero and ability notes read as the card names", () => {
    renderFacts([
      { type: "ability_used", player_id: "p1", value: "leaders:keleresheroodlynn", detail: "predicts For; 6 additional votes" },
      { type: "ability_used", player_id: "p1", value: "technologies:asn", detail: "resolves PRODUCTION in System 105" },
    ] as Activity["facts"]);
    expect(screen.getByText("Odlynn Myrr")).toBeTruthy();
    expect(screen.getByText("Agency Supply Network")).toBeTruthy();
  });
});
