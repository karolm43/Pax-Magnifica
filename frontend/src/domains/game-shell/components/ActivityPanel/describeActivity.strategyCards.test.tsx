import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "hacan", color: "red", display_name: "The Emirates", is_bot: false },
    p2: { faction: "sol", color: "blue", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function activity(facts: Activity["facts"], actor = "p1"): Activity {
  return {
    kind: "scoring",
    action: "update",
    actor_id: actor,
    target_id: null,
    subject: null,
    detail: null,
    round: 2,
    phase: "agenda",
    facts,
  } as Activity;
}

function renderFacts(facts: Activity["facts"]) {
  const described = describeActivity(activity(facts), ctx);
  render(<>{described.facts.map((f) => <div key={f.key}>{f.text}</div>)}</>);
  return described.facts;
}

describe("describeActivity — PAX pool strategy cards (T-0189)", () => {
  it("an agenda-exhausted pool card names the card and the returned trade goods", () => {
    const facts = renderFacts([
      {
        type: "strategy_card_exhausted",
        player_id: null,
        value: "3",
        detail: "trade_goods",
      },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/exhausted/)).toHaveTextContent(/exhausted Politics/);
    expect(screen.getByText(/returned to the supply/)).toBeTruthy();
  });

  it("a pool card readied in the status phase names the card", () => {
    const facts = renderFacts([
      { type: "strategy_card_readied", player_id: null, value: "3", detail: null },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/readied/)).toHaveTextContent(/readied Politics/);
  });
});
