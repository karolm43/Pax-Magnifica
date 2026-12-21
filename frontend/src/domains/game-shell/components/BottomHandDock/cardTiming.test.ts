import { describe, expect, it } from "vitest";
import { actionCards } from "@/entities/data/actionCards";
import { timingWord, type TimingWord } from "./cardTiming";

/** Expected word for every distinct `window` in the action-card catalog. */
const EXPECTED: Record<string, TimingWord | null> = {
  Action: "ACTION",
  "After 1 of your ships is destroyed during a space combat": "AFTER",
  "After 2 of your neighbors resolve a transaction": "AFTER",
  "After an agenda is revealed": "AFTER",
  "After another player activates a system that contains 1 of your command tokens": "AFTER",
  "After another player activates a system that contains 1 or more of your structures": "AFTER",
  "After another player activates a system that contains your units": "AFTER",
  "After another player commits units to land on a planet you control": "AFTER",
  "After another player discards an action card that has a component action": "AFTER",
  "After another player gains control of a planet you control": "AFTER",
  "After another player makes a BOMBARDMENT, SPACE CANNON, or ANTI-FIGHTER BARRAGE roll": "AFTER",
  "After another player moves ships into a system that contains your ships": "AFTER",
  "After another player's ship uses SUSTAIN DAMAGE to cancel a hit produced by your units or abilities":
    "AFTER",
  "After the active player moves ships into the active system during a tactical action": "AFTER",
  "After the speaker votes on an agenda": "AFTER",
  "After you activate a system that contains 1 or more of your ships": "AFTER",
  "After you activate a system that contains another player's ships": "AFTER",
  "After you activate a system": "AFTER",
  "After you activate an anomaly": "AFTER",
  "After you cast votes on an outcome of an agenda": "AFTER",
  "After you perform an action": "AFTER",
  "After you win a space combat": "AFTER",
  "After your ground forces make combat rolls during a round of ground combat": "AFTER",
  "After your opponent declares a retreat during a space combat": "AFTER",
  "At the end of any player's turn, if there are at least 2 players who have not passed": "END",
  "At the end of any player's turn, if you have passed": "END",
  "At the start of a combat round": "START",
  "At the start of a combat": "START",
  "At the start of an invasion in a system that contains 1 or more of your opponents' PDS units":
    "START",
  "At the start of an invasion": "START",
  "At the start of another player's turn, if they have a readied strategy card": "START",
  'At the start of the "Announce Retreats" step of space combat, if you are the defender': "START",
  "At the start of the agenda phase": "START",
  "At the start of the first round of a space combat": "START",
  "At the start of the strategy phase": "START",
  "At the start or end of a combat round": "START/END",
  "Before you assign hits produced by another player's SPACE CANNON roll": "BEFORE",
  "Before you assign hits to your ships during a space combat": "BEFORE",
  "Before you roll dice for ANTI-FIGHTER BARRAGE": "BEFORE",
  "During the agenda phase when an outcome would be resolved": "WHEN",
  "When 1 or more of your units use PRODUCTION": "WHEN",
  "When an agenda is revealed": "WHEN",
  "When another player chooses a strategy card during the strategy phase": "WHEN",
  "When another player is elected as the outcome of an agenda": "WHEN",
  'When another player plays an action card other than "Sabotage"': "WHEN",
  "When another player would perform a strategic action": "WHEN",
  "When one of your ships uses SUSTAIN DAMAGE during combat": "WHEN",
  "When you are elected as the outcome of an agenda": "WHEN",
  "When you are negotiating a transaction": "WHEN",
  "When you gain control of a planet": "WHEN",
  "When you would return your strategy card(s) during the status phase": "WHEN",
  "When your last ship in the active system is destroyed": "WHEN",
};

describe("timingWord (T-0847)", () => {
  it("maps every distinct catalog window to its exact expected word", () => {
    const windows = new Set(actionCards.map((card) => card.window));
    expect(windows.size).toBeGreaterThan(0);
    for (const window of windows) {
      expect(EXPECTED, `missing expectation for ${JSON.stringify(window)}`).toHaveProperty(window);
      expect(timingWord(window), `window: ${JSON.stringify(window)}`).toBe(EXPECTED[window]);
    }
  });

  it("maps the six openings to their words", () => {
    expect(timingWord("Action")).toBe("ACTION");
    expect(timingWord("After you perform an action")).toBe("AFTER");
    expect(timingWord("When an agenda is revealed")).toBe("WHEN");
    expect(timingWord("Before you roll dice for ANTI-FIGHTER BARRAGE")).toBe("BEFORE");
    expect(timingWord("At the start of the agenda phase")).toBe("START");
    expect(timingWord("At the end of any player's turn")).toBe("END");
  });

  it("preserves both openings for a combined timing window", () => {
    expect(timingWord("At the start or end of a combat round")).toBe("START/END");
    expect(timingWord("At the end or start of a round")).toBe("START/END");
  });

  it("returns null for empty or unrecognised text", () => {
    expect(timingWord("")).toBeNull();
    expect(timingWord("Free-form timing")).toBeNull();
  });
});
