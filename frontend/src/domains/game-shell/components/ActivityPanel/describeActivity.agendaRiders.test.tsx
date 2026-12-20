import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "red", display_name: "Jace", is_bot: false },
    p2: { faction: "hacan", color: "green", display_name: "Hugi", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function activity(action: string, facts: Activity["facts"] = []): Activity {
  return {
    kind: "scoring",
    action,
    actor_id: "p1",
    target_id: null,
    subject: null,
    detail: null,
    round: 3,
    phase: "agenda",
    facts,
  } as Activity;
}

describe("describeActivity — agenda riders (R_agenda_phase notes/8-9)", () => {
  it("says who chose which successful rider resolves first", () => {
    const described = describeActivity(activity("agenda.rider"), ctx);
    render(<>{described.headline}</>);
    expect(document.body.textContent ?? "").toMatch(/chose which successful rider resolves first/);
  });

  it("one line per settled rider with the prediction result", () => {
    const described = describeActivity(
      activity("agenda.rider", [
        { type: "rider_settled", player_id: "p1", value: "trade_rider", detail: "for", delta: 1 },
        { type: "rider_settled", player_id: "p2", value: "imp_rider", detail: "against", delta: 0 },
      ] as unknown as Activity["facts"]),
      ctx,
    );
    render(<>{described.facts.map((f) => <div key={f.key}>{f.text}</div>)}</>);
    const text = document.body.textContent ?? "";
    expect(described.facts).toHaveLength(2);
    expect(text).toMatch(/prediction on For was correct/);
    expect(text).toMatch(/prediction on Against missed/);
    expect(text).not.toMatch(/rider_settled/);
    expect(described.facts.map((f) => f.tone)).toEqual(["good", "bad"]);
  });
});

describe("describeActivity — agenda voting (T-0418)", () => {
  it("says a PAX player unable to vote could not vote, not abstained", () => {
    const described = describeActivity(activity("agenda.cannot_vote"), ctx);
    render(<>{described.headline}</>);
    const text = document.body.textContent ?? "";
    expect(text).toMatch(/could not vote/);
    expect(text).not.toMatch(/abstained/);
  });

  it("still says a voluntary abstention abstained", () => {
    const described = describeActivity(activity("agenda.abstain"), ctx);
    render(<>{described.headline}</>);
    expect(document.body.textContent ?? "").toMatch(/abstained/);
  });

  it("a counted vote keeps a space between the number and votes", () => {
    const described = describeActivity(
      { ...activity("agenda.vote"), detail: "3", subject: "for" },
      ctx,
    );
    render(<>{described.headline}</>);
    expect(document.body.textContent ?? "").toMatch(/cast 3 votes for For/);
  });
});
