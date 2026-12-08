import { describe, expect, it } from "vitest";
import {
  headerWindow,
  proseClauseOf,
  rulesSegments,
  splitTimingSegments,
  timingWindowOf,
} from "./timingSegments";

/*
 * T-0232: every timing window inside a card's rules text is a window, not prose - the window on its
 * own line and the timing clause that opens a paragraph. Fixtures are the PAX texts as the engine
 * sends them (assets/data/leaders/black_spectrum.json).
 */
const TRAKKAN_WINDOW =
  "When 1 or more of your units make a roll for a unit ability:";
const TRAKKAN_TEXT = [
  "Your units in systems that contain your command tokens and are adjacent to the active system can make rolls for their unit abilities.",
  "",
  TRAKKAN_WINDOW,
  "You may choose 1 of those units to roll 1 additional die.",
].join("\n");

const ELDER_WINDOW = "After a planet is readied during the action phase:";
const ELDER_TEXT = [
  "Each planet you exhaust to cast votes provides 1 additional vote.",
  "",
  "Game effects cannot prevent you from voting on an agenda.",
  "",
  `${ELDER_WINDOW} `,
  "",
  "You may move 1 of your units on that planet into coexistence on a planet in an adjacent system.",
].join("\n");

// 2RAM (bsp_l1z1xcommander): no window field, the window opens the second paragraph.
const TWO_RAM_TEXT = [
  "Game effects cannot prevent you from using BOMBARDMENT.",
  "",
  "At the start of a space combat, if the number of planets in the active system is equal to or greater than the number of your dreadnoughts in that system, choose 1 of them to roll 1 additional die and to apply +1 to its roll results during this combat.",
].join("\n");

// Claire Gibson (bsp_solcommander): no window field, both paragraphs open with a timing.
const CLAIRE_TEXT = [
  "During the Move Ships step, your ships may transport infantry from systems containing your command tokens, and you can land infantry on your planets along their movement path.",
  "",
  "When you are the defender you may resolve 1 additional transaction with 1 neighbor of your choice.",
].join("\n");

describe("timingWindowOf", () => {
  it("reads a window printed on its own line", () => {
    expect(timingWindowOf(TRAKKAN_WINDOW)).toBe(TRAKKAN_WINDOW);
    expect(timingWindowOf(`  ${ELDER_WINDOW} `)).toBe(ELDER_WINDOW);
    expect(timingWindowOf("At any time:")).toBe("At any time:");
    expect(timingWindowOf("ACTION:")).toBe("ACTION:");
    expect(timingWindowOf("During combat:")).toBe("During combat:");
  });

  it("leaves prose alone", () => {
    // A label, not a timing window.
    expect(timingWindowOf("Action cards are adjusted as follows:")).toBeNull();
    // A window phrase inside a sentence, not opening it.
    expect(
      timingWindowOf(
        "You may purge this card; if you do, when your opponent's ships are destroyed during this combat, place matching ships.",
      ),
    ).toBeNull();
    // A timing phrase without its colon.
    expect(timingWindowOf("After you win a space combat")).toBeNull();
  });
});

describe("proseClauseOf", () => {
  it("marks the timing clause that opens a paragraph, up to its comma", () => {
    expect(proseClauseOf("At the start of a space combat, if the number of planets…")).toBe(
      "At the start of a space combat,",
    );
    expect(proseClauseOf("During the Move Ships step, your ships may transport infantry.")).toBe(
      "During the Move Ships step,",
    );
  });

  it("marks the trigger when the card has no comma", () => {
    expect(
      proseClauseOf("When you are the defender you may resolve 1 additional transaction."),
    ).toBe("When you are the defender");
  });

  it("marks a note whose window ends in a colon inside the paragraph", () => {
    expect(
      proseClauseOf("When you cast votes: You may exhaust up to 3 of the Nekro player's planets."),
    ).toBe("When you cast votes:");
  });

  it("never marks the middle of a sentence", () => {
    expect(
      proseClauseOf(
        "You may purge this card; if you do, when your opponent's ships are destroyed, place ships.",
      ),
    ).toBeNull();
    expect(proseClauseOf("Your units in systems that contain your command tokens can roll.")).toBeNull();
    expect(proseClauseOf("Game effects cannot prevent you from voting on an agenda.")).toBeNull();
  });

  it("leaves a paragraph without a clause break plain", () => {
    expect(proseClauseOf("During setup place the 2 Cheiran dreadnought and 1 Cheiran mech tokens.")).toBeNull();
  });

  it("does not mark an anaphoric opening (it names no window of its own)", () => {
    expect(proseClauseOf("When you do, remove 1 of your units from the game board.")).toBeNull();
    expect(proseClauseOf("After you do so, place the token on your faction sheet.")).toBeNull();
  });

  it("does not mark labels or unit abilities that end in a colon", () => {
    expect(proseClauseOf("Choose 1:")).toBeNull();
    expect(proseClauseOf("PRODUCTION 2:")).toBeNull();
    expect(timingWindowOf("Choose 1:")).toBeNull();
    expect(timingWindowOf("PRODUCTION 2:")).toBeNull();
  });

  it("reads an inline ACTION window", () => {
    expect(
      proseClauseOf(
        "ACTION: Commit up to 3 infantry from your reinforcements to any non-home planets.",
      ),
    ).toBe("ACTION:");
  });

  it("marks no clause when the card prints a header window", () => {
    const text = "During this invasion, apply -4 to the result of each BOMBARDMENT roll.";
    expect(splitTimingSegments(text, { clauses: false })).toEqual([{ kind: "text", text }]);
  });
});

describe("splitTimingSegments", () => {
  it("splits Trrakan into prose, window, prose, keeping the break before the window", () => {
    expect(splitTimingSegments(TRAKKAN_TEXT)).toEqual([
      {
        kind: "text",
        text: "Your units in systems that contain your command tokens and are adjacent to the active system can make rolls for their unit abilities.\n\n",
      },
      { kind: "window", text: TRAKKAN_WINDOW },
      { kind: "text", text: "You may choose 1 of those units to roll 1 additional die." },
    ]);
  });

  it("finds Elder Qanoj's window in the text even though it has none in a field", () => {
    const segments = splitTimingSegments(ELDER_TEXT);
    expect(segments.filter((segment) => segment.kind === "window")).toEqual([
      { kind: "window", text: ELDER_WINDOW },
    ]);
    expect(segments).toHaveLength(3);
  });

  it("splits 2RAM into prose and the clause that opens its second paragraph", () => {
    expect(splitTimingSegments(TWO_RAM_TEXT)).toEqual([
      { kind: "text", text: "Game effects cannot prevent you from using BOMBARDMENT.\n\n" },
      { kind: "clause", text: "At the start of a space combat," },
      {
        kind: "text",
        text: " if the number of planets in the active system is equal to or greater than the number of your dreadnoughts in that system, choose 1 of them to roll 1 additional die and to apply +1 to its roll results during this combat.",
      },
    ]);
  });

  it("splits Claire Gibson into both of her timing clauses", () => {
    const clauses = splitTimingSegments(CLAIRE_TEXT).filter((segment) => segment.kind === "clause");
    expect(clauses).toEqual([
      { kind: "clause", text: "During the Move Ships step," },
      { kind: "clause", text: "When you are the defender" },
    ]);
  });

  it("keeps the blank lines inside prose", () => {
    expect(splitTimingSegments("One.\n\nTwo.")).toEqual([
      { kind: "text", text: "One.\n\nTwo." },
    ]);
  });
});

describe("headerWindow", () => {
  it("drops the header when the text already prints it as a window line", () => {
    expect(headerWindow(TRAKKAN_WINDOW, TRAKKAN_TEXT)).toBeNull();
    expect(
      headerWindow("When 1 or more of your units make a roll for a unit ability", TRAKKAN_TEXT),
    ).toBeNull();
  });

  it("drops the header when the text opens with the same timing clause", () => {
    expect(headerWindow("When you gain this card", "When you gain this card, gain 1 victory point.")).toBeNull();
    expect(
      headerWindow("When you are the defender", CLAIRE_TEXT),
    ).toBeNull();
  });

  it("keeps the header when the text carries another window or none", () => {
    expect(headerWindow(ELDER_WINDOW, "You may move 1 of your units.")).toBe(ELDER_WINDOW);
    expect(headerWindow("After you roll dice for a unit ability:", "You may reroll any of those dice.")).toBe(
      "After you roll dice for a unit ability:",
    );
    expect(headerWindow(null, ELDER_TEXT)).toBeNull();
    expect(headerWindow("  ", "Text.")).toBeNull();
  });

  it("drops a header the text repeats on the same line", () => {
    expect(
      headerWindow("ACTION:", "ACTION: Commit up to 3 infantry from your reinforcements."),
    ).toBeNull();
    expect(headerWindow("At any time:", "At any time: You may exhaust this card.")).toBeNull();
    // No comma, no permission word: still the same window, printed once.
    expect(
      headerWindow("When you gain this card", "When you gain this card you gain 1 victory point."),
    ).toBeNull();
  });

  it("keeps a header whose text opens with a different timing", () => {
    expect(
      headerWindow("At the start of an invasion", "During this invasion, apply -4 to each roll."),
    ).toBe("At the start of an invasion");
  });
});

describe("rulesSegments", () => {
  it("prints Trrakan's window once", () => {
    const windows = rulesSegments(TRAKKAN_WINDOW, TRAKKAN_TEXT).filter(
      (segment) => segment.kind === "window",
    );
    expect(windows).toHaveLength(1);
    expect(windows[0].text).toBe(TRAKKAN_WINDOW);
  });

  it("leads with the header window when the text has none", () => {
    expect(rulesSegments("After you roll dice for a unit ability:", "You may reroll any of those dice.")).toEqual([
      { kind: "window", text: "After you roll dice for a unit ability:" },
      { kind: "text", text: "You may reroll any of those dice." },
    ]);
  });

  it("prints Elder Qanoj without a header", () => {
    expect(rulesSegments(null, ELDER_TEXT).filter((segment) => segment.kind === "window")).toHaveLength(1);
  });

  it("does not add a header that the text opens with", () => {
    const segments = rulesSegments("When you are the defender", CLAIRE_TEXT);
    expect(segments.filter((segment) => segment.kind === "window")).toHaveLength(0);
    expect(segments.filter((segment) => segment.kind === "clause")).toHaveLength(2);
  });

  it("leaves the prose of a card that prints its header window alone", () => {
    expect(
      rulesSegments("At the start of an invasion", "During this invasion, apply -4 to each roll."),
    ).toEqual([
      { kind: "window", text: "At the start of an invasion" },
      { kind: "text", text: "During this invasion, apply -4 to each roll." },
    ]);
  });

  it("prints the inline ACTION window of a text that repeats the header once", () => {
    const segments = rulesSegments("ACTION:", "ACTION: Commit up to 3 infantry from your reinforcements.");
    expect(segments.filter((segment) => segment.kind === "window")).toHaveLength(0);
    expect(segments[0]).toEqual({ kind: "clause", text: "ACTION:" });
  });
});
