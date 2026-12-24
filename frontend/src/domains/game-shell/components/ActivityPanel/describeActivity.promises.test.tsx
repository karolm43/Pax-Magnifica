import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

// T-0888 (R47 47.9): promise cards and proposals, public and private.
const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "red", display_name: "Red", is_bot: false },
    p2: { faction: "hacan", color: "blue", display_name: "Blue", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function entry(
  action: Activity["action"],
  detail: string | null,
  facts: Activity["facts"] = [],
): Activity {
  return {
    kind: "economy",
    action,
    actor_id: "p1",
    target_id: "p2",
    subject: null,
    detail,
    round: 1,
    phase: "action",
    facts,
  };
}

function headlineText(action: Activity["action"], detail: string | null): string {
  render(<h1>{describeActivity(entry(action, detail), ctx).headline}</h1>);
  return screen.getByRole("heading").textContent ?? "";
}

describe("describeActivity: promises and proposals", () => {
  it.each([
    ["promise.give", null, "Red gave Blue a promise"],
    ["promise.give", "private", "Red gave Blue a private promise"],
    ["promise.kept", null, "Red: Blue kept a promise"],
    ["promise.kept", "private", "Red: Blue kept a private promise"],
    ["promise.broken", null, "Red: Blue broke a promise"],
    ["promise.broken", "private", "Red: Blue broke a private promise"],
    ["promise.reveal", null, "Red showed the table a promise Blue broke"],
    ["promise.settle", "private", "Red settled a private deal with Blue"],
    ["proposal.create", "private", "Red proposed a private deal to Blue"],
    ["proposal.change", null, "Red answered Blue with another proposal"],
    ["proposal.agree", null, "Red agreed on a deal with Blue"],
    ["proposal.decline", "private", "Red declined a private deal with Blue"],
  ] as const)("%s (%s)", (action, detail, text) => {
    expect(headlineText(action, detail)).toBe(text);
  });

  it("tells the public text of a promise as a fact", () => {
    const promise = {
      type: "promise",
      player_id: "p2",
      value: "p1",
      detail: "I will not attack you",
    } as Activity["facts"][number];
    const { facts } = describeActivity(entry("promise.broken", null, [promise]), ctx);
    render(<ul>{facts.map((fact) => <li key={fact.key}>{fact.text}</li>)}</ul>);
    expect(screen.getByRole("listitem").textContent).toBe(
      "Blue: promised Red: I will not attack you",
    );
  });

  it("has no line for a promise without a text", () => {
    const silent = {
      type: "promise",
      player_id: "p2",
      value: "p1",
      detail: null,
    } as Activity["facts"][number];
    expect(describeActivity(entry("promise.give", null, [silent]), ctx).facts).toHaveLength(0);
  });
});
