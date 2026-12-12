import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

// T-0404: a generic ``update`` entry (quiet/unparsed label, often actorless) must be
// headed by its main fact - never "State updated" / "Result of …'s action" while it
// carries facts. Names come from the fact's player / the entry actor via ``name()``.
const ctx: ActivityContext = {
  players: {
    p1: { faction: "sol", color: "red", display_name: "Red", is_bot: false },
    p2: { faction: "arborec", color: "green", display_name: "Green", is_bot: false },
  },
  systemName: (pos) => (pos === "112" ? "Mecatol Rex" : `System ${pos}`),
  systemHint: () => "",
};

const SYSTEM = "112";

type EntryOverrides = Omit<Partial<Activity>, "facts"> & { facts?: unknown };

function activity(overrides: EntryOverrides): Activity {
  return {
    kind: "misc",
    action: "update",
    actor_id: null,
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

function expectNamed(headline: HTMLElement, ...expected: string[]) {
  for (const text of expected) expect(headline).toHaveTextContent(text);
  expect(headline).not.toHaveTextContent("State updated");
  expect(headline).not.toHaveTextContent("Result of");
}

describe("describeActivity — update entries are named from their facts (T-0404)", () => {
  it("actorless trade goods are named from the fact's player", () => {
    const headline = renderHeadline(
      activity({ facts: [{ type: "tg", player_id: "p2", delta: 3 }] }),
    );
    expectNamed(headline, "Green", "gained 3 trade goods");
  });

  it("actorless victory points are named from the fact's player", () => {
    const headline = renderHeadline(
      activity({ facts: [{ type: "vp", player_id: "p1", delta: 1 }] }),
    );
    expectNamed(headline, "Red", "gained 1 VP");
  });

  it("a commodities change names its delta (actorless)", () => {
    expectNamed(
      renderHeadline(activity({ facts: [{ type: "commodities", player_id: "p2", delta: -1 }] })),
      "Green",
      "lost 1 commodity",
    );
  });

  it("a command token change names its pool (actorless)", () => {
    expectNamed(
      renderHeadline(
        activity({ facts: [{ type: "cc", player_id: "p1", value: "fleet_cc", delta: 1 }] }),
      ),
      "Red",
      "gained 1 fleet command token",
    );
  });

  it("a hand change names what was drawn (actorless)", () => {
    expectNamed(
      renderHeadline(
        activity({ facts: [{ type: "hand", player_id: "p2", value: "action_cards", delta: 2 }] }),
      ),
      "Green",
      "drew 2 action cards",
    );
  });

  it("a technology names the resolved card, not the raw id (actorless)", () => {
    const headline = renderHeadline(
      activity({ facts: [{ type: "tech", player_id: "p2", value: "gd" }] }),
    );
    expectNamed(headline, "Green", "researched Gravity Drive");
    expect(headline.textContent).not.toMatch(/\bgd\b/);
  });

  it("a gained planet names the planet (actorless)", () => {
    const headline = renderHeadline(
      activity({ facts: [{ type: "planet_gained", player_id: "p1", value: "lodor" }] }),
    );
    expectNamed(headline, "Red", "gained Lodor");
    expect(headline.textContent).not.toMatch(/lodor/);
  });

  it("produced units name count and type (actorless)", () => {
    const headline = renderHeadline(
      activity({ facts: [{ type: "units", player_id: "p2", value: "cruiser", delta: 2 }] }),
    );
    expectNamed(headline, "Green", "gained 2 cruisers");
  });

  it("a move names the ships and the destination system (actorless)", () => {
    const headline = renderHeadline(
      activity({
        facts: [{ type: "moved", player_id: "p2", value: "cruiser", delta: 2, detail: SYSTEM }],
      }),
    );
    expectNamed(headline, "Green", "moved 2 cruisers", "Mecatol Rex");
  });

  it("a landing names the ground forces and the planet (actorless)", () => {
    const headline = renderHeadline(
      activity({
        facts: [{ type: "landed", player_id: "p1", value: "fighter", delta: 2, detail: "lodor" }],
      }),
    );
    expectNamed(headline, "Red", "landed 2 fighters", "Lodor");
  });

  it("a played action card names the card (actorless)", () => {
    const headline = renderHeadline(
      activity({ facts: [{ type: "action_card", player_id: "p2", value: "sabo1" }] }),
    );
    expectNamed(headline, "Green", "played Sabotage");
    expect(headline.textContent).not.toMatch(/sabo1/);
  });

  it("a scored objective names the objective (actorless)", () => {
    const headline = renderHeadline(
      activity({ facts: [{ type: "objective_scored", player_id: "p1", value: "amass_wealth" }] }),
    );
    expectNamed(headline, "Red", "scored Amass Wealth");
  });

  it("an exhausted pool strategy card names the card (actorless)", () => {
    const headline = renderHeadline(
      activity({
        facts: [{ type: "strategy_card_exhausted", player_id: null, value: "3", detail: "trade_goods" }],
      }),
    );
    expectNamed(headline, "exhausted Politics");
  });

  it("a gained relic names the relic (actorless)", () => {
    const headline = renderHeadline(
      activity({
        facts: [
          { type: "relic", player_id: "p1", value: "shard", detail: "gained", delta: null, copy_number: 2 },
        ],
      }),
    );
    expectNamed(headline, "Red", "gained relic", "Shard of the Throne");
  });

  it("an unlocked breakthrough is named without its raw id (actorless)", () => {
    const headline = renderHeadline(
      activity({ facts: [{ type: "breakthrough_unlocked", player_id: "p2", value: "cabalbt" }] }),
    );
    expectNamed(headline, "Green", "unlocked");
    expect(headline.textContent).not.toMatch(/cabalbt/);
  });

  it("a command token placement names the system (actorless)", () => {
    const headline = renderHeadline(
      activity({ facts: [{ type: "system_token", player_id: "p1", value: SYSTEM }] }),
    );
    expectNamed(headline, "Red", "placed a command token in", "Mecatol Rex");
  });

  it("a phase start is impersonal and needs no actor", () => {
    const headline = renderHeadline(
      activity({ facts: [{ type: "phase_started", player_id: null, value: "action" }] }),
    );
    expectNamed(headline, "Action phase begins");
  });

  it("the Speaker fact names its player (actorless)", () => {
    const headline = renderHeadline(
      activity({ facts: [{ type: "speaker", player_id: "p2" }] }),
    );
    expectNamed(headline, "Green became Speaker");
  });

  it("an entry with an actor but an unlisted first fact is not 'Result of …'", () => {
    const headline = renderHeadline(
      activity({
        actor_id: "p1",
        facts: [{ type: "planet_exhausted", player_id: "p1", value: "lodor" }],
      }),
    );
    expectNamed(headline, "Red", "exhausted Lodor");
  });

  it("a named fact outranks an earlier resource delta (priority order)", () => {
    const headline = renderHeadline(
      activity({
        facts: [
          { type: "tg", player_id: "p2", delta: 1 },
          { type: "tech", player_id: "p2", value: "gd" },
        ],
      }),
    );
    expectNamed(headline, "Green", "researched Gravity Drive");
  });

  it("a family without its own headline reuses its fact line (attached card)", () => {
    const headline = renderHeadline(
      activity({
        actor_id: "p1",
        facts: [{ type: "attached", player_id: "p1", value: "aw1", detail: "lodor" }],
      }),
    );
    expectNamed(headline, "Abandoned Warehouses", "attached to", "Lodor");
    expect(headline.textContent).not.toMatch(/aw1/);
  });

  it("'State updated' survives only for an entry with no fact at all", () => {
    const headline = renderHeadline(activity({ facts: [] }));
    expect(headline).toHaveTextContent("State updated");
  });
});
