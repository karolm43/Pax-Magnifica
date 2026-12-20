import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "red", display_name: "Jace", is_bot: false },
    p2: { faction: "winnu", color: "blue", display_name: "Nicole", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function activity(
  overrides: Partial<Activity> & { facts: Activity["facts"] },
): Activity {
  return {
    kind: "turn",
    action: "setup.home",
    actor_id: "p1",
    target_id: null,
    subject: null,
    detail: null,
    round: 1,
    phase: "strategy",
    ...overrides,
  } as Activity;
}

function renderActivity(entry: Activity) {
  const view = describeActivity(entry, ctx);
  render(
    <>
      <h1>{view.headline}</h1>
      {view.facts.map((fact) => (
        <div key={fact.key}>{fact.text}</div>
      ))}
    </>,
  );
  return view;
}

describe("describeActivity — setup HOME and automatic reveal (T-0593)", () => {
  it("setup.home names the player, the placed units and the planet", () => {
    renderActivity(
      activity({
        facts: [
          {
            type: "setup_placement",
            player_id: "p1",
            value: "jord",
            units: { infantry: 2, pds: 1, spacedock: 1 },
          },
        ] as unknown as Activity["facts"],
      }),
    );
    expect(screen.getByRole("heading")).toHaveTextContent("Jace set up their home");
    expect(screen.getByText(/placed/)).toHaveTextContent(
      "placed 2 infantry, 1 pds, 1 spacedock on Jord",
    );
  });

  it("a starting tech chosen in setup reads 'starts with <tech>'", () => {
    renderActivity(
      activity({
        actor_id: "p2",
        facts: [
          {
            type: "tech",
            player_id: "p2",
            value: "nm",
            detail: null,
            delta: null,
          },
        ] as unknown as Activity["facts"],
      }),
    );
    expect(screen.getByRole("heading")).toHaveTextContent(
      "Nicole set up their home",
    );
    expect(screen.getByText(/starts with/)).toHaveTextContent(
      "starts with Neural Motivator",
    );
  });

  it("the automatic Custodians placement and Stage I reveal reach the feed", () => {
    renderActivity(
      activity({
        facts: [
          { type: "setup_placement", player_id: "p1", value: "jord", units: { infantry: 5, spacedock: 1 } },
          { type: "custodians_placed", player_id: null, value: null, detail: null, delta: null },
          { type: "objective_revealed", player_id: null, value: "expand_borders", detail: null, delta: null },
        ] as unknown as Activity["facts"],
      }),
    );
    expect(screen.getByText("The Custodians token is placed on Mecatol Rex")).toBeTruthy();
    expect(screen.getByText(/Objective revealed/)).toHaveTextContent(
      "Objective revealed: Expand Borders",
    );
  });

  it("setup.faction names a flipped faction like faction_flipped does", () => {
    renderActivity(
      activity({
        action: "setup.faction",
        actor_id: null,
        subject: "obsidian",
        facts: [],
      }),
    );
    expect(screen.getByRole("heading")).toHaveTextContent("The Obsidian joined the table");
  });

  it("a quiet commit closing setup is headed by the Custodians placement", () => {
    const view = renderActivity(
      activity({
        action: "update",
        actor_id: null,
        facts: [
          { type: "custodians_placed", player_id: null, value: null, detail: null, delta: null },
          { type: "objective_revealed", player_id: null, value: "expand_borders", detail: null, delta: null },
        ] as unknown as Activity["facts"],
      }),
    );
    expect(view.headline).toBeTruthy();
    expect(screen.getByRole("heading")).toHaveTextContent(
      "The Custodians token is placed on Mecatol Rex",
    );
    expect(screen.getByText(/Objective revealed/)).toHaveTextContent(
      "Objective revealed: Expand Borders",
    );
  });
});
