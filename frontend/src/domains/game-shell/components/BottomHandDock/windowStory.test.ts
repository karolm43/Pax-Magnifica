import { describe, expect, it } from "vitest";
import type { WindowFactsData, WindowResultData } from "@/entities/data/types";
import {
  WINDOW_PASS_LINES,
  WINDOW_STORIES,
  windowPassLine,
  windowResultNotice,
  windowStory,
  type WindowStoryResolvers,
} from "./windowStory";

const resolvers: WindowStoryResolvers = {
  player: (id) => ({ p1: "Letnev", p2: "Hacan" })[id] ?? id,
  system: (pos) => ({ "18": "Mecatol Rex" })[pos] ?? pos,
  unit: (base) => ({ dreadnought: "Dreadnought", cruiser: "Cruiser" })[base] ?? base,
  component: (id) => ({ law_x: "Class Action", dh1: "Direct Hit" })[id] ?? id,
};

const facts = (over: Partial<WindowFactsData> = {}): WindowFactsData => ({
  actor: "p1",
  target: null,
  attacker: "p1",
  defender: "p2",
  system: "18",
  planet: null,
  units: [],
  hits: null,
  hitsBy: {},
  hitsLeft: null,
  card: null,
  kind: null,
  ...over,
});

describe("windowStory (T-0886)", () => {
  it("the story and pass tables cover the same kinds, every one with real text", () => {
    expect(Object.keys(WINDOW_STORIES).sort()).toEqual(Object.keys(WINDOW_PASS_LINES).sort());
    for (const kind of Object.keys(WINDOW_STORIES)) {
      // No fallback: the kind must resolve through its own table entry.
      expect(WINDOW_STORIES[kind]?.(resolvers, facts()).length).toBeGreaterThan(0);
      expect(windowPassLine(kind)).toMatch(/^If you pass:/);
      expect(windowStory(kind, facts(), "A label", resolvers)).not.toBe(
        "A reaction window is open.",
      );
    }
  });

  it("a missing actor never leaves a leading space", () => {
    const text = windowStory(
      "agenda.revealed/after",
      facts({ actor: null, card: "law_x" }),
      "label",
      resolvers,
    );
    expect(text).toBe("A player revealed Class Action.");
    expect(text.startsWith(" ")).toBe(false);
  });

  it("a planet named like its system is printed once", () => {
    const text = windowStory(
      "planet.control_gained/after",
      facts({ planet: "Mecatol Rex" }),
      "label",
      resolvers,
    );
    expect(text).toBe("Letnev gained control of Mecatol Rex.");
    const moves = windowStory(
      "tactical.ships_moved/after",
      facts({ planet: "Mecatol Rex" }),
      "label",
      resolvers,
    );
    expect(moves).toBe("Letnev moved ships into Mecatol Rex.");
    expect(moves).not.toContain("Mecatol Rex in Mecatol Rex");
  });

  it("the counter window's pass line lets Sabotage cancel (62.9)", () => {
    expect(windowPassLine("sabotage", true)).toBe(
      "If you pass: Sabotage cancels the card unless somebody cancels the Sabotage.",
    );
    expect(windowPassLine("sabotage")).toContain("resolves unless");
    expect(windowPassLine("combat.roll/before", false, facts({ kind: "afb" }))).toBe(
      "If you pass: the Anti-Fighter Barrage roll happens.",
    );
    expect(windowPassLine("combat.roll/before", false, facts({ kind: "space" }))).toBe(
      "If you pass: the combat roll happens.",
    );
  });

  it("the sabotage story says who played which card, on whom and where", () => {
    expect(
      windowStory("sabotage", facts({ target: "p2", card: "dh1" }), "label", resolvers),
    ).toBe("Letnev played Direct Hit on Hacan in Mecatol Rex.");
    expect(windowStory("sabotage", facts({ card: "dh1" }), "label", resolvers)).toBe(
      "Letnev played Direct Hit in Mecatol Rex.",
    );
  });

  it("the AFB window is named by the facts kind", () => {
    expect(
      windowStory("combat.roll/before", facts({ kind: "afb" }), "label", resolvers),
    ).toContain("Anti-Fighter Barrage");
    expect(
      windowStory("combat.roll/before", facts({ kind: "space" }), "label", resolvers),
    ).toContain("Before the combat roll");
  });

  it("hits to assign: unknown count is left out, never a default 0", () => {
    const unknown = windowStory(
      "combat.hits_assigned/before",
      facts({ actor: "p2", hits: null, hitsBy: {} }),
      "label",
      resolvers,
    );
    expect(unknown).toBe("Hacan assigns hits in Mecatol Rex.");
    expect(unknown).not.toContain("0 hits");
    const known = windowStory(
      "combat.hits_assigned/before",
      facts({ actor: "p1", hits: 3 }),
      "label",
      resolvers,
    );
    expect(known).toBe("Letnev has 3 hits to assign in Mecatol Rex.");
  });

  it("sustain names the fleet, the ship, the system and the hits left", () => {
    expect(
      windowStory(
        "unit.sustain_damage/after",
        facts({ units: ["dreadnought"], hitsLeft: 1 }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev sustained damage on a Dreadnought in Mecatol Rex: 1 hit left to assign.");
  });

  it("a combat roll names both sides and their hits", () => {
    const text = windowStory(
      "combat.roll/after",
      facts({ hitsBy: { p1: 2, p2: 1 } }),
      "label",
      resolvers,
    );
    expect(text).toContain("Letnev");
    expect(text).toContain("Hacan");
    expect(text).toContain("Mecatol Rex");
    expect(text).toContain("2 hits to assign");
    expect(text).toContain("1 hit to assign");
    expect(text).not.toContain("1 hits");
  });

  it("unknown facts fall back to the label plus who and where", () => {
    expect(windowStory("some.new/after", facts(), "After something", resolvers)).toBe(
      "Letnev after something in Mecatol Rex.",
    );
    expect(windowStory("some.new/after", null, null, resolvers)).toBe(
      "A reaction window is open.",
    );
  });

  it("the pass line names what follows for sabotage", () => {
    expect(windowPassLine("sabotage")).toContain("resolves");
  });
});

describe("windowResultNotice (T-0886)", () => {
  const result = (over: Partial<WindowResultData>): WindowResultData => ({
    seq: 1,
    kind: "pause",
    label: "After the combat roll",
    cardId: null,
    playedBy: [],
    cancelled: null,
    ...over,
  });

  it("nobody reacted in a pause", () => {
    expect(windowResultNotice(result({}), resolvers)).toBe(
      "Nobody reacted (After the combat roll).",
    );
  });

  it("a played card in a pause names who played (card, note or component alike)", () => {
    expect(windowResultNotice(result({ playedBy: ["p1", "p2"] }), resolvers)).toBe(
      "Letnev and Hacan made a play in the reaction window.",
    );
  });

  it("sabotage cancelled and resolved", () => {
    expect(
      windowResultNotice(
        result({ kind: "sabotage", cardId: "dh1", cancelled: true, playedBy: ["p2"] }),
        resolvers,
      ),
    ).toBe("Hacan cancelled Direct Hit.");
    expect(
      windowResultNotice(
        result({ kind: "sabotage", cardId: "dh1", cancelled: false }),
        resolvers,
      ),
    ).toBe("Direct Hit resolved.");
  });
});
