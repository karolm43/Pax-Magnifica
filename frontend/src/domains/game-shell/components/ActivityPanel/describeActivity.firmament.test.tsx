import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "obsidian", color: "purple", display_name: "Vos", is_bot: false },
    p2: { faction: "sol", color: "red", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function renderFacts(facts: Activity["facts"]) {
  const activity = {
    kind: "component",
    action: "faction-component.play",
    actor_id: "p1",
    target_id: null,
    subject: null,
    detail: null,
    round: 3,
    phase: "action",
    facts,
  } as Activity;
  const described = describeActivity(activity, ctx);
  render(<>{described.facts.map((f) => <div key={f.key}>{f.text}</div>)}</>);
  return described.facts;
}

describe("describeActivity — the Firmament / the Obsidian (RULES.md 62.30)", () => {
  it("describes plots, Plots Within Plots and the flip in plain English", () => {
    const facts = renderFacts([
      { type: "plot_placed", player_id: "p1", value: "1", detail: "p2" },
      { type: "plot_token", player_id: "p1", value: "1", detail: "p2" },
      { type: "plot_secret", player_id: "p1", value: "mrm", detail: "p2" },
      { type: "plot_revealed", player_id: "p1", value: "seethe", delta: 1 },
      { type: "faction_flipped", player_id: "p1", value: "obsidian", detail: "firmament", position: "104" },
      { type: "obsidian_fx", player_id: "p1", value: "104", detail: "obsidian_orchestra" },
    ] as unknown as Activity["facts"]);
    expect(facts).toHaveLength(5); // the board-effect fact is not a line
    const text = document.body.textContent ?? "";
    expect(text).toMatch(/placed facedown plot #1 with .*'s control token/);
    expect(text).toMatch(/control token on plot #1/);
    expect(text).toMatch(/secret objective .* with\s*Plots Within Plots \(no victory point\)/);
    expect(text).toMatch(/revealed plot #1: Seethe/);
    expect(text).toMatch(/became The Obsidian \(was The Firmament\)/);
    expect(text).not.toMatch(/plot_placed|plot_secret|faction_flipped|obsidian_fx/);
  });
});
