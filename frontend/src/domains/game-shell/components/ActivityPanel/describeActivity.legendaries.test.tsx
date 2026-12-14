import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

// T-0551 (R60 60.7): one named feed line per DS legendary use - the planet whose card was
// exhausted, what it did and the system(s) it landed in (Domna's move nets to zero in the
// plain unit totals, so the fact carries both systems).
const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "red", display_name: "Red", is_bot: false },
  },
  systemName: (pos) => `System ${pos}`,
  systemHint: () => "",
};

type EntryOverrides = Omit<Partial<Activity>, "facts"> & { facts?: unknown };

function activity(overrides: EntryOverrides): Activity {
  return {
    kind: "misc",
    action: "update",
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

function renderEntry(entry: Activity): HTMLElement {
  const view = describeActivity(entry, ctx);
  render(
    <>
      <h1 data-testid="headline">{view.headline}</h1>
      {view.facts.map((f) => (
        <div key={f.key}>{f.text}</div>
      ))}
    </>,
  );
  return screen.getByTestId("headline");
}

describe("describeActivity — DS legendary abilities (T-0551)", () => {
  it("Silence places a cruiser in a named system", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "silence",
            detail: "cruiser",
            position: "102",
            units: { cruiser: 1 },
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent("used Silence: placed 1 cruiser in System 102");
  });

  it("Echo places a frontier token in a named system", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "echo",
            detail: "frontier_token",
            position: "103",
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent("used Echo: placed a frontier token in System 103");
  });

  it("Prism purges one technology and gains another (T-0552)", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "prism",
            detail: "md|sr",
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(/purged/);
    expect(headline).toHaveTextContent(/gained/);
  });

  it("Tarrock predicts an outcome aloud (T-0552)", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "tarrock",
            detail: "for",
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent("used Tarrock: predicted For");
  });

  it("Tarrock's correct prediction drew a secret objective (T-0552)", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "tarrock_result",
            player_id: "p1",
            value: "tarrock",
            detail: "for",
            delta: 1,
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(/correct/);
    expect(headline).toHaveTextContent(/secret objective/);
  });

  it("Tarrock's wrong prediction drew nothing (T-0552)", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "tarrock_result",
            player_id: "p1",
            value: "tarrock",
            detail: "for",
            delta: 0,
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(/wrong/);
  });

  it("Domna moves one ship from the source system to the destination", () => {
    const headline = renderEntry(
      activity({
        facts: [
          {
            type: "legendary_ability",
            player_id: "p1",
            value: "domna",
            detail: "destroyer",
            source_position: "101",
            position: "104",
            units: { destroyer: 1 },
          },
        ],
      }),
    );
    expect(headline).toHaveTextContent(
      "used Domna: moved 1 destroyer from System 101 to System 104",
    );
  });
});
