import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  players: {
    p1: { faction: "l1z1x", color: "red", display_name: "The Mindnet", is_bot: false },
    p2: { faction: "sol", color: "blue", display_name: "Jace", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

function activity(facts: Activity["facts"], actor = "p1"): Activity {
  return {
    kind: "combat",
    action: "combat.round",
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

describe("describeActivity — PAX technology facts (T-0110)", () => {
  it("a repaired ship names the unit and its system", () => {
    const facts = renderFacts([
      {
        type: "repaired",
        player_id: "p1",
        value: "dreadnought",
        detail: "space",
        position: "000",
        delta: 1,
      },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/repaired 1 Dreadnought in/)).toBeTruthy();
    expect(screen.getByText(/System 000/)).toBeTruthy();
  });

  it("a repaired ground force names the planet", () => {
    renderFacts([
      {
        type: "repaired",
        player_id: "p1",
        value: "mech",
        detail: "mr",
        position: "000",
        delta: 1,
      },
    ] as Activity["facts"]);
    expect(screen.getByText(/repaired 1 Mech on/)).toBeTruthy();
    expect(screen.getByText("Mecatol Rex")).toBeTruthy();
  });

  it("an exhausted technology names the card", () => {
    const facts = renderFacts([
      { type: "tech_exhausted", player_id: "p1", value: "da" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/exhausted/)).toHaveTextContent(/exhausted Duranium Armor/);
  });

  it("a readied technology names the card (Super Dreadnought II, T-0113)", () => {
    const facts = renderFacts([
      { type: "tech_readied", player_id: "p1", value: "gd" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/readied/)).toHaveTextContent(/readied Gravity Drive/);
  });

  it("a prevented destruction names the planet and the count (X-89 PAX, T-0226a)", () => {
    const facts = renderFacts([
      {
        type: "destruction_prevented",
        player_id: "p1",
        value: "mr",
        position: "000",
        delta: 2,
      },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/2 ground forces not destroyed on/)).toBeTruthy();
    expect(screen.getByText("Mecatol Rex")).toBeTruthy();
  });

  it("a prevented ship destruction names the system (Metali Void Shielding PAX, T-0242)", () => {
    const facts = renderFacts([
      {
        // The backend's real shape: a ship rescue carries the system in ``position`` and no
        // planet (``value`` is null), unlike the X-89 ground-force fact.
        type: "destruction_prevented",
        player_id: "p1",
        value: null,
        detail: null,
        position: "101",
        delta: 1,
        units: { destroyer: 1 },
      },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/1 ship not destroyed in/)).toBeTruthy();
    expect(screen.getByText("System 101")).toBeTruthy();
  });

  it("a supernova names the system (Prototype War Sun II, T-0113)", () => {
    const facts = renderFacts([
      { type: "supernova", player_id: "p1", position: "101" },
    ] as Activity["facts"]);
    expect(facts).toHaveLength(1);
    expect(screen.getByText(/supernova/)).toHaveTextContent(/System 101/);
  });
});
