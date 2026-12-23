import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, tacticalFinishedText, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: { p1: { faction: "sol", color: "blue", display_name: "Jace", is_bot: false } },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};
const show = (action: string, facts: object[]) => {
  const entry = { kind: "tactical", action, actor_id: "p1", target_id: null, subject: null, detail: null, round: 3, phase: "action", facts };
  const { headline, facts: lines } = describeActivity(entry as unknown as Activity, ctx);
  render(<><h1>{headline}</h1>{lines.map((f) => <p key={f.key}>{f.text}</p>)}</>);
  return lines;
};
const fact = { type: "tactical_finished", player_id: "p1", value: "moved", detail: "INVASION,PRODUCTION" };

describe("the end of a tactical action (T-0881)", () => {
  it("is one line: it ended, the ships, the steps passed over", () => {
    expect(show("tactical.end", [fact])).toHaveLength(0);
    expect(screen.getByRole("heading")).toHaveTextContent("finished the tactical action. Ships moved. No invasion or production.");
  });

  it("rides as a fact on another commit, and an older entry has no sentence", () => {
    show("agenda.confirm", [fact]);
    expect(screen.getByText(/Tactical action finished\. Ships moved\./)).toBeInTheDocument();
  });

  it("an entry from an older save keeps its headline", () => {
    show("tactical.end", []);
    expect(screen.getByRole("heading").textContent).toMatch(/finished the tactical action$/);
  });

  it.each([
    [null, "No ships moved."],
    ["PRODUCTION", "No ships moved. No production."],
    ["SPACE_COMBAT,INVASION,PRODUCTION", "No ships moved. No battle, invasion or production."],
  ])("%s", (detail, text) => expect(tacticalFinishedText({ value: "not_moved", detail })).toBe(text));

  it("ships lost on the way did not move there", () =>
    expect(tacticalFinishedText({ value: "none_arrived", detail: "PRODUCTION" })).toBe("No ships arrived. No production."));
});
