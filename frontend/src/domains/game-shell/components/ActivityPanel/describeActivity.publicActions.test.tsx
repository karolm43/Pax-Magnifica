import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Activity } from "@/api/useBoardEditor";
import { describeActivity, type ActivityContext } from "./describeActivity";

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
    kind: "tactical",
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

function renderEntry(entry: Activity, table: ActivityContext = ctx) {
  const view = describeActivity(entry, table);
  render(
    <div>
      <h1 data-testid="headline">{view.headline}</h1>
      <ul>
        {view.facts.map((fact) => (
          <li key={fact.key}>{fact.text}</li>
        ))}
      </ul>
    </div>,
  );
  return {
    headline: screen.getByTestId("headline"),
    lines: screen.queryAllByRole("listitem").map((li) => li.textContent ?? ""),
  };
}

describe("describeActivity — public actions reach the feed (T-0274)", () => {
  it("activation names the system", () => {
    const { headline } = renderEntry(
      activity({
        action: "tactical.activate",
        subject: SYSTEM,
        facts: [{ type: "system_token", player_id: "p1", value: SYSTEM }],
      }),
    );
    expect(headline).toHaveTextContent("Red activated Mecatol Rex");
  });

  it("activation names the ships moved in when the entry carries them", () => {
    // The backend puts the moved ships in ``tactical.move``; a bundle (if one ever appears) reads
    // as one sentence: "activated Mecatol Rex with 2 cruisers, 1 carrier".
    const { headline } = renderEntry(
      activity({
        action: "tactical.activate",
        subject: SYSTEM,
        facts: [
          { type: "moved", player_id: "p1", value: "cruiser", delta: 2, detail: SYSTEM },
          { type: "moved", player_id: "p1", value: "carrier", delta: 1, detail: SYSTEM },
        ],
      }),
    );
    expect(headline).toHaveTextContent(
      "Red activated Mecatol Rex with 2 cruisers, 1 carrier",
    );
  });

  it("a move names the fleet per type, not just a count", () => {
    const { headline } = renderEntry(
      activity({
        action: "tactical.move",
        subject: "101",
        facts: [
          { type: "moved", player_id: "p1", value: "cruiser", delta: 2, detail: SYSTEM },
          { type: "moved", player_id: "p1", value: "carrier", delta: 1, detail: SYSTEM },
          { type: "move_route", player_id: "p1", route: ["101", SYSTEM] },
        ],
      }),
    );
    expect(headline).toHaveTextContent(
      "Red moved 2 cruisers, 1 carrier from System 101 to Mecatol Rex",
    );
  });

  it("an exploration draw names the planet and the card once", () => {
    const { headline, lines } = renderEntry(
      activity({
        kind: "exploration",
        action: "explore.draw",
        subject: "aw1",
        detail: "lodor",
        facts: [
          {
            type: "explore_card",
            player_id: "p1",
            value: "aw1",
            detail: "industrial",
          },
          { type: "card_revealed", player_id: "p1", value: "aw1", detail: "drawn" },
        ],
      }),
    );
    expect(headline).toHaveTextContent("Red explored Lodor: Abandoned Warehouses");
    // T-0274 review: the headline carries the card, so the two reveal facts are not repeated.
    expect(lines).toHaveLength(0);
    expect(headline.textContent).not.toMatch(/aw1|lodor/);
  });

  it("a Distant Suns draw with no card chosen reads only the planet", () => {
    const { headline } = renderEntry(
      activity({
        kind: "exploration",
        action: "explore.draw",
        // A pending pair: the backend names no card yet, the planet stays in ``detail``.
        subject: null,
        detail: "lodor",
        facts: [],
      }),
    );
    expect(headline).toHaveTextContent("Red explored Lodor");
    expect(headline.textContent?.replace(/\s+/g, " ").trim()).toBe("Red explored Lodor");
  });

  it("an exploration resolve shows what the card gave", () => {
    const { headline } = renderEntry(
      activity({
        kind: "exploration",
        action: "explore.resolve",
        subject: "aw1",
        detail: "Gained 1 trade good.",
      }),
    );
    expect(headline).toHaveTextContent(
      "Red resolved Abandoned Warehouses — Gained 1 trade good.",
    );
  });

  it("research names the technology once", () => {
    const { headline, lines } = renderEntry(
      activity({
        kind: "misc",
        action: "tech.research",
        subject: "gd",
        facts: [{ type: "tech", player_id: "p1", value: "gd" }],
      }),
    );
    expect(headline).toHaveTextContent("Red researched Gravity Drive");
    // The headline already carries the fact, so the line is not repeated.
    expect(lines).toHaveLength(0);
    expect(headline.textContent).not.toMatch(/\bgd\b/);
  });

  it("a technology from a relic or agenda is gained, not researched", () => {
    const { headline } = renderEntry(
      activity({
        kind: "misc",
        action: "tech.gained",
        subject: "gd",
        facts: [{ type: "tech", player_id: "p1", value: "gd" }],
      }),
    );
    expect(headline).toHaveTextContent("Red gained Gravity Drive");
    expect(headline.textContent).not.toMatch(/researched/);
  });

  it("production names what came out of it", () => {
    const { headline } = renderEntry(
      activity({
        action: "tactical.produce",
        subject: SYSTEM,
        facts: [
          { type: "units", player_id: "p1", value: "cruiser", delta: 2 },
          { type: "units", player_id: "p1", value: "carrier", delta: 1 },
          { type: "units", player_id: "p1", value: "infantry", delta: 2 },
          // An upgrade consumes a ship in the same commit; only gains belong in the headline.
          { type: "units", player_id: "p1", value: "destroyer", delta: -1 },
        ],
      }),
    );
    expect(headline).toHaveTextContent(
      "Red produced 2 cruisers, 1 carrier, 2 infantry in Mecatol Rex",
    );
  });

  it("capture names the planet from subject and skips the duplicate planet_gained line", () => {
    const { headline, lines } = renderEntry(
      activity({
        action: "tactical.capture",
        subject: "lodor",
        detail: SYSTEM,
        facts: [{ type: "planet_gained", player_id: "p1", value: "lodor" }],
      }),
    );
    expect(headline).toHaveTextContent("Red took control of Lodor");
    expect(headline.textContent).not.toMatch(/of 112/);
    expect(lines.join(" ")).not.toContain("gained Lodor");
  });

  it("a score names the objective and the points", () => {
    const { headline, lines } = renderEntry(
      activity({
        kind: "scoring",
        action: "objective.score",
        subject: "amass_wealth",
        facts: [{ type: "vp", player_id: "p1", delta: 1 }],
      }),
    );
    expect(headline).toHaveTextContent("Red scored Amass Wealth");
    expect(lines).toContain("+1 VP");
  });

  it("a component action names the component it used", () => {
    const { headline } = renderEntry(
      activity({
        action: "tactical.component",
        subject: "sabo1",
        detail: "action_card",
        facts: [{ type: "action_card", player_id: "p1", value: "sabo1" }],
      }),
    );
    expect(headline).toHaveTextContent("Red played Sabotage");
  });

  it("a settled reaction pause renders one grouped pass line with the window label", () => {
    // T-0333: one reactions_passed fact per passer, all carrying the pause label; the
    // dedicated entry's headline groups them and no per-pass lines repeat below.
    const { headline, lines } = renderEntry(
      activity({
        kind: "turn",
        action: "reactions.passed",
        subject: "After the agenda is revealed",
        facts: [
          { type: "reactions_passed", player_id: "p1", detail: "After the agenda is revealed" },
          { type: "reactions_passed", player_id: "p2", detail: "After the agenda is revealed" },
        ],
      }),
    );
    expect(headline).toHaveTextContent("Red");
    expect(headline).toHaveTextContent("Green");
    expect(headline).toHaveTextContent("passed");
    expect(headline).toHaveTextContent("After the agenda is revealed");
    expect(lines).toHaveLength(0);
    expect(headline.textContent).not.toMatch(/auto|manual/i);
  });

  it.each([
    ["everyone", ["p1", "p2", "p3"], "Everyone passed · Ships move"],
    ["everyone but one", ["p2", "p3"], "Everyone but Red passed · Ships move"],
  ])("a pass of %s is one short line that unfolds to the names (T-0867)", (_who, passers, line) => {
    const { headline } = renderEntry(
      activity({
        kind: "turn",
        action: "reactions.passed",
        subject: "Ships move",
        facts: passers.map((player_id) => ({ type: "reactions_passed", player_id, detail: "Ships move" })),
      }),
      { ...ctx, players: { ...ctx.players, p3: { faction: "hacan", color: "yellow", display_name: "Yellow", is_bot: false } } },
    );
    const summary = headline.querySelector("summary")!;
    expect(summary.textContent?.replace(/\s+/g, " ").trim()).toBe(line);
    const names = screen.getByText("Yellow");
    expect(summary).not.toContainElement(names);
    expect(names).not.toBeVisible();
    fireEvent.click(summary);
    expect(names).toBeVisible();
  });

  it("a single passer renders one name with no comma", () => {
    const { headline, lines } = renderEntry(
      activity({
        kind: "turn",
        action: "reactions.passed",
        subject: "After the agenda is revealed",
        facts: [
          { type: "reactions_passed", player_id: "p2", detail: "After the agenda is revealed" },
        ],
      }),
    );
    expect(headline.textContent?.replace(/\s+/g, " ").trim()).toBe(
      "Green passed · After the agenda is revealed",
    );
    expect(headline.textContent).not.toContain(",");
    expect(lines).toHaveLength(0);
  });

  it("a grouped pass fact riding another entry renders as one line, not per passer", () => {
    const { headline, lines } = renderEntry(
      activity({
        action: "tactical.activate",
        subject: SYSTEM,
        facts: [
          { type: "system_token", player_id: "p1", value: SYSTEM },
          { type: "reactions_passed", player_id: "p1", detail: "At the start of the agenda phase" },
          { type: "reactions_passed", player_id: "p2", detail: "At the start of the agenda phase" },
        ],
      }),
    );
    expect(headline).toHaveTextContent("Red activated Mecatol Rex");
    const grouped = lines.filter((line) => line.includes("passed"));
    expect(grouped).toHaveLength(1);
    expect(grouped[0]).toContain("Red");
    expect(grouped[0]).toContain("Green");
    expect(grouped[0]).toContain("At the start of the agenda phase");
    expect(grouped[0]).not.toMatch(/auto|manual/i);
  });

  it("an unknown component id reads as a component, never as a raw id", () => {
    const { headline } = renderEntry(
      activity({
        action: "tactical.component",
        subject: "not_a_real_component",
        detail: null,
      }),
    );
    expect(headline).toHaveTextContent("Red used a component");
    expect(headline.textContent).not.toMatch(/not_a_real_component|Not A Real Component/);
  });

  it("a card_revealed fact with a planet names it in the feed line (T-0487)", () => {
    const { lines } = renderEntry(
      activity({
        action: "tactical.activate",
        subject: SYSTEM,
        facts: [
          { type: "system_token", player_id: "p1", value: SYSTEM },
          {
            type: "card_revealed",
            player_id: "p1",
            value: "aw1",
            detail: "drawn",
            planet: "lodor",
            position: SYSTEM,
          },
        ],
      }),
    );
    const line = lines.find((l) => l.includes("Abandoned Warehouses")) ?? "";
    expect(line).toContain("on Lodor");
    expect(line).not.toMatch(/lodor/);
  });

  it("a frontier card_revealed fact names the system (T-0487)", () => {
    const frontier = renderEntry(
      activity({
        action: "tactical.activate",
        subject: SYSTEM,
        facts: [
          { type: "system_token", player_id: "p1", value: SYSTEM },
          {
            type: "card_revealed",
            player_id: "p1",
            value: "urf1",
            detail: "drawn",
            planet: null,
            position: SYSTEM,
          },
        ],
      }),
    );
    const line = frontier.lines.find((l) => l.includes("drawn")) ?? "";
    expect(line).toContain("in Mecatol Rex");
  });

  it("a card_revealed fact without a place renders as before (T-0487)", () => {
    const plain = renderEntry(
      activity({
        action: "tactical.activate",
        subject: SYSTEM,
        facts: [
          { type: "system_token", player_id: "p1", value: SYSTEM },
          { type: "card_revealed", player_id: "p1", value: "urf1", detail: "drawn" },
        ],
      }),
    );
    const line = plain.lines.find((l) => l.includes("drawn")) ?? "";
    expect(line).not.toMatch(/on |in Mecatol/);
  });
});
