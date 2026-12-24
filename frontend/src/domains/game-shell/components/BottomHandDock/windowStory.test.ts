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
  unit: (base) => ({ dreadnought: "Dreadnought", cruiser: "Cruiser", infantry: "Infantry" })[base] ?? base,
  component: (id) =>
    ({
      law_x: "Class Action",
      dh1: "Direct Hit",
      censure: "Censure",
      exchangeprogram: "Exchange Program",
      scuttle: "Scuttle",
      repeal: "Repeal Law",
      lead_rider: "Leadership Rider",
      strategize1: "Strategize",
      abs: "Ancient Burial Sites",
      lieinwait: "Lie in Wait",
      sabo1: "Sabotage",
      fs1: "Forward Supply Base",
      investments: "Manipulate Investments",
      arch_expedition: "Archaeological Expedition",
      divert_funding: "Divert Funding",
      plagiarize: "Plagiarize",
      seize: "Seize Artifact",
      fire_team: "Fire Team",
      sh1: "Shields Holding",
    })[id] ?? id,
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
  systems: [],
  planets: [],
  players: [],
  cards: [],
  amount: null,
  announced: [],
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

  it("the sabotage story names every announced choice (T-0901)", () => {
    // Exchange Program: partner and both planets.
    expect(
      windowStory(
        "sabotage",
        facts({
          card: "exchangeprogram",
          players: ["p2"],
          planets: ["Bereg", "Industrex"],
          system: null,
        }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev played Exchange Program on Hacan, Bereg and Industrex.");
    // Scuttle: the ships counted, and their systems.
    expect(
      windowStory(
        "sabotage",
        facts({ card: "scuttle", systems: ["000"], units: ["cruiser", "cruiser", "dreadnought"] }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev played Scuttle in 000 with 2 Cruisers and Dreadnought.");
    // A variable cost names the amount.
    expect(
      windowStory("sabotage", facts({ card: "dh1", amount: 5, system: null }), "label", resolvers),
    ).toBe("Letnev played Direct Hit paying 5.");
    // Attempt 3: a zero cost is never said as "paying 0".
    expect(
      windowStory("sabotage", facts({ card: "dh1", amount: 0, system: null }), "label", resolvers),
    ).toBe("Letnev played Direct Hit.");
  });

  it("the sabotage story names each kind of announced choice (attempt 2)", () => {
    // Repeal Law: the targeted law card.
    expect(
      windowStory("sabotage", facts({ card: "repeal", cards: ["censure"], system: null }), "label", resolvers),
    ).toBe("Letnev played Repeal Law on Censure.");
    // A rider: the predicted outcome and the token numbers.
    expect(
      windowStory(
        "sabotage",
        facts({
          card: "lead_rider",
          system: null,
          announced: [
            { kind: "outcome", text: "Hacan" },
            { kind: "number", text: "tokens to the tactical pool: 2" },
          ],
        }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev played Leadership Rider predicting Hacan (tokens to the tactical pool: 2).");
    // Strategize: the strategy card by name.
    expect(
      windowStory(
        "sabotage",
        facts({ card: "strategize1", system: null, announced: [{ kind: "strategy", text: "Politics" }] }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev played Strategize (Politics).");
    // PAX Ancient Burial Sites and Arch Expedition: the trait / deck.
    expect(
      windowStory(
        "sabotage",
        facts({ card: "abs", system: null, announced: [{ kind: "trait", text: "cultural trait" }] }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev played Ancient Burial Sites (cultural trait).");
    expect(
      windowStory(
        "sabotage",
        facts({
          card: "arch_expedition",
          system: null,
          announced: [{ kind: "trait", text: "industrial exploration deck" }],
        }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev played Archaeological Expedition (industrial exploration deck).");
    // Lie in Wait: the taken cards come from hidden hands and are never named.
    expect(
      windowStory("sabotage", facts({ card: "lieinwait", system: null }), "label", resolvers),
    ).toBe("Letnev played Lie in Wait.");
    // Manipulate Investments: how many trade goods on which strategy card.
    expect(
      windowStory(
        "sabotage",
        facts({
          card: "investments",
          system: null,
          announced: [{ kind: "number", text: "3 trade goods on Politics" }],
        }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev played Manipulate Investments (3 trade goods on Politics).");
    // A gained technology (Plagiarize) and a returned one (Divert Funding).
    expect(
      windowStory(
        "sabotage",
        facts({
          card: "plagiarize",
          system: null,
          announced: [{ kind: "technology", text: "Antimass Deflectors technology" }],
        }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev played Plagiarize (Antimass Deflectors technology).");
    // A relic fragment (Seize Artifact).
    expect(
      windowStory(
        "sabotage",
        facts({
          card: "seize",
          players: ["p2"],
          system: null,
          announced: [{ kind: "fragment", text: "Crimson Card" }],
        }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev played Seize Artifact on Hacan (Crimson Card).");
    // Dice to reroll (Fire Team) and hits to cancel (Shields Holding).
    expect(
      windowStory(
        "sabotage",
        facts({ card: "fire_team", system: null, announced: [{ kind: "dice", text: "rerolling 2 dice" }] }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev played Fire Team rerolling 2 dice.");
    expect(
      windowStory(
        "sabotage",
        facts({
          card: "sh1",
          system: null,
          announced: [{ kind: "number", text: "hits to cancel: 2" }],
        }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev played Shields Holding (hits to cancel: 2).");
    // Counted ground forces (Ghost Squad moving two infantry reads the same way).
    expect(
      windowStory(
        "sabotage",
        facts({ card: "dh1", system: null, units: ["infantry", "infantry"] }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev played Direct Hit with 2 Infantry.");
  });

  it("an old facts payload without the new list fields still reads (attempt 2)", () => {
    const old = facts({ target: "p2", card: "dh1" });
    delete old.systems;
    delete old.planets;
    delete old.players;
    delete old.cards;
    delete old.amount;
    delete old.announced;
    expect(windowStory("sabotage", old, "label", resolvers)).toBe(
      "Letnev played Direct Hit on Hacan in Mecatol Rex.",
    );
  });

  it("committed units: on a planet, in a system (T-0901 step 6)", () => {
    expect(
      windowStory(
        "tactical.units_committed/after",
        facts({ planet: "Bereg", system: "101" }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev committed units on Bereg in 101.");
    expect(
      windowStory(
        "tactical.units_committed/after",
        facts({ planet: null, system: "101" }),
        "label",
        resolvers,
      ),
    ).toBe("Letnev committed units in 101.");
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
