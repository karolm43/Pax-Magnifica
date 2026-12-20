import { cleanup, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

const ctx: ActivityContext = {
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
  players: {
    p1: { faction: "sol", color: "red", display_name: "Red", is_bot: false },
    p2: { faction: "arborec", color: "green", display_name: "Green", is_bot: false },
  },
};

type EntryOverrides = Omit<Partial<Activity>, "facts"> & { facts?: unknown };

function activity(overrides: EntryOverrides): Activity {
  return {
    kind: "tactical",
    action: "tech.exhaust",
    actor_id: "p1",
    target_id: null,
    subject: null,
    detail: null,
    round: 3,
    phase: "action",
    facts: [],
    ...overrides,
  } as unknown as Activity;
}

function renderHeadline(entry: Activity): HTMLElement {
  const view = describeActivity(entry, ctx);
  render(<h1 data-testid="headline">{view.headline}</h1>);
  return screen.getByTestId("headline");
}

describe("describeActivity — host editor toggles name the affected player", () => {
  it("host readies p2's tech while p1 is active", () => {
    const headline = renderHeadline(
      activity({
        actor_id: "p1",
        subject: "da",
        facts: [{ type: "tech_readied", player_id: "p2", value: "da" }],
      }),
    );
    expect(headline).toHaveTextContent("Green readied Duranium Armor");
    expect(headline).not.toHaveTextContent("Red");

    cleanup();
    const fallback = renderHeadline(activity({ actor_id: "p1", subject: "da" }));
    expect(fallback).toHaveTextContent("Red exhausted Duranium Armor");
  });

  it("host exhausts p2's tech while p1 is active", () => {
    const headline = renderHeadline(
      activity({
        actor_id: "p1",
        subject: "da",
        facts: [{ type: "tech_exhausted", player_id: "p2", value: "da" }],
      }),
    );
    expect(headline).toHaveTextContent("Green exhausted Duranium Armor");
    expect(headline).not.toHaveTextContent("Red");
  });

  it("host changes p2's leader state while p1 is active", () => {
    const headline = renderHeadline(
      activity({
        action: "leader.state",
        actor_id: "p1",
        subject: "solhero",
        detail: "unlocked",
        facts: [{ type: "leader", player_id: "p2", value: "solhero", detail: "unlocked" }],
      }),
    );
    expect(headline).toHaveTextContent("Green unlocked Jace X, 4th Air Legion");
    expect(headline).not.toHaveTextContent("Red");
  });
});
