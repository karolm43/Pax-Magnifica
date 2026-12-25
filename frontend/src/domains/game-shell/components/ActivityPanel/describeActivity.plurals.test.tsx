import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

/** One thing is singular, two are plural - as a line under a headline and as the headline (T-0944). */
const ctx: ActivityContext = {
  players: { p1: { faction: "sol", color: "red", display_name: "Red", is_bot: false } },
  systemName: (position) => `System ${position}`,
  systemHint: () => "",
};
const text = (activity: object, part: "line" | "headline") => {
  const view = describeActivity(
    { kind: "misc", action: "scoring.finish", actor_id: "p1", target_id: null, subject: null, detail: null, round: 1, phase: "action", facts: [], ...activity } as unknown as Activity,
    ctx,
  );
  const shown = part === "line" ? view.facts[0]?.text : view.headline;
  return (render(<p>{shown}</p>).container.textContent ?? "").replace(/\s+/g, " ").trim();
};
const fact = (over: object) => ({ player_id: "p1", value: null, detail: null, delta: null, ...over });

describe("describeActivity - singular and plural", () => {
  it.each([
    [{ type: "hand", value: "action_cards" }, -1, "lost 1 action card", -2, "lost 2 action cards"],
    [{ type: "hand", value: "secret_objectives" }, 1, "drew 1 secret objective", 2, "drew 2 secret objectives"],
    [{ type: "hand", value: "promissory_notes" }, 1, "drew 1 promissory note", 3, "drew 3 promissory notes"],
    [{ type: "tg" }, 1, "+1 trade good", 2, "+2 trade goods"],
    [{ type: "tg" }, -1, "-1 trade good", -3, "-3 trade goods"],
    [{ type: "commodities" }, 1, "+1 commodity", -2, "-2 commodities"],
    [{ type: "units", value: "cruiser" }, 1, "+1 Cruiser", -2, "-2 Cruisers"],
    [{ type: "units", value: "infantry" }, 1, "+1 Infantry", 2, "+2 Infantry"],
    [{ type: "units", value: "pds" }, 1, "+1 Pds", 2, "+2 Pds"],
    [{ type: "moved", value: "carrier", detail: "101" }, 1, "1 Carrier to System 101", 2, "2 Carriers to System 101"],
    [{ type: "landed", value: "mech", detail: "jord" }, 1, "1 Mech landed on Jord", 2, "2 Mechs landed on Jord"],
    [{ type: "repaired", value: "dreadnought", detail: "space" }, 1, "repaired 1 Dreadnought", 2, "repaired 2 Dreadnoughts"],
    [{ type: "carried", value: "fighter" }, 1, "carried 1 Fighter", 2, "carried 2 Fighters"],
    [{ type: "rift_lost", value: "destroyer", detail: "101" }, 1, "lost 1 Destroyer to", 2, "lost 2 Destroyers to"],
  ])("line %o", (over, one, single, many, plural) => {
    const line = (delta: number) => text({ facts: [fact({ ...over, delta })] }, "line");
    expect(`${line(one)} `).toContain(`${single} `);
    expect(`${line(many)} `).toContain(`${plural} `);
  });

  it.each([
    [{ type: "tg" }, "gained 1 trade good", "gained 2 trade goods"],
    [{ type: "commodities" }, "gained 1 commodity", "gained 2 commodities"],
    [{ type: "hand", value: "action_cards" }, "drew 1 action card", "drew 2 action cards"],
  ])("headline %o", (over, single, plural) => {
    const headline = (delta: number) => text({ action: "update", facts: [fact({ ...over, delta })] }, "headline");
    expect(headline(1)).toBe(`Red ${single}`);
    expect(headline(2)).toBe(`Red ${plural}`);
  });

  it("votes", () => {
    const vote = (detail: string | null) => text({ kind: "scoring", action: "agenda.vote", subject: "for", detail }, "headline");
    expect(vote("1")).toContain("cast 1 vote for");
    expect(vote("4")).toContain("cast 4 votes for");
    expect(vote(null)).toContain("cast votes for");
  });
});
