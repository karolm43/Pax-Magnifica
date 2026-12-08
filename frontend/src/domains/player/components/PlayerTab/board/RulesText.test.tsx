import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import styles from "./RulesText.module.css";
import { RulesText } from "./RulesText";

/*
 * T-0232: the board's rules text prints every timing window in the sheet's window style - the
 * window on its own line and the timing clause that opens a paragraph - and the header window once.
 * Fixtures are the PAX texts the engine sends (black_spectrum.json).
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
  `${ELDER_WINDOW} `,
  "You may move 1 of your units on that planet into coexistence on a planet in an adjacent system.",
].join("\n");

const TWO_RAM_TEXT = [
  "Game effects cannot prevent you from using BOMBARDMENT.",
  "",
  "At the start of a space combat, if the number of planets in the active system is equal to or greater than the number of your dreadnoughts in that system, choose 1 of them to roll 1 additional die and to apply +1 to its roll results during this combat.",
].join("\n");

const CLAIRE_TEXT = [
  "During the Move Ships step, your ships may transport infantry from systems containing your command tokens, and you can land infantry on your planets along their movement path.",
  "",
  "When you are the defender you may resolve 1 additional transaction with 1 neighbor of your choice.",
].join("\n");

const count = (haystack: string, needle: string) =>
  haystack.split(needle).length - 1;

describe("RulesText timing windows", () => {
  it("highlights Trrakan's window inside the text without printing the header twice", () => {
    const { container } = render(
      <RulesText timing={TRAKKAN_WINDOW} text={TRAKKAN_TEXT} />,
    );
    const windows = container.querySelectorAll("b");

    expect(windows).toHaveLength(1);
    expect(windows[0].textContent?.trim()).toBe(TRAKKAN_WINDOW);
    expect(windows[0].classList.contains(styles.window)).toBe(true);
    expect(count(container.textContent ?? "", TRAKKAN_WINDOW)).toBe(1);
    expect(container.textContent).toContain("Your units in systems");
    expect(container.textContent).toContain(
      "You may choose 1 of those units to roll 1 additional die.",
    );
  });

  it("highlights Elder Qanoj's window although the card has no header window", () => {
    const { container } = render(<RulesText text={ELDER_TEXT} />);
    const windows = container.querySelectorAll("b");

    expect(windows).toHaveLength(1);
    expect(windows[0].textContent?.trim()).toBe(ELDER_WINDOW);
    expect(windows[0].classList.contains(styles.window)).toBe(true);
    expect(container.textContent).toContain(
      "You may move 1 of your units on that planet into coexistence",
    );
  });

  it("marks 2RAM's prose timing clause without breaking the sentence", () => {
    const { container } = render(<RulesText text={TWO_RAM_TEXT} />);
    const clauses = [...container.querySelectorAll("b")];

    expect(clauses).toHaveLength(1);
    expect(clauses[0].textContent).toBe("At the start of a space combat,");
    expect(clauses[0].classList.contains(styles.clause)).toBe(true);
    // Not a window line: the clause runs on in its own paragraph.
    expect(clauses[0].classList.contains(styles.window)).toBe(false);
    expect(container.querySelectorAll("p")).toHaveLength(1);
    expect(container.textContent).toContain(
      "At the start of a space combat, if the number of planets in the active system",
    );
  });

  it("marks both of Claire Gibson's prose timing clauses", () => {
    const { container } = render(<RulesText text={CLAIRE_TEXT} />);
    const clauses = [...container.querySelectorAll("b")];

    expect(clauses.map((clause) => clause.textContent)).toEqual([
      "During the Move Ships step,",
      "When you are the defender",
    ]);
    expect(clauses.every((clause) => clause.classList.contains(styles.clause))).toBe(true);
    expect(container.textContent).toContain(
      "When you are the defender you may resolve 1 additional transaction",
    );
  });

  it("prints an official card's single window as before", () => {
    const { container } = render(
      <RulesText
        timing="After you roll dice for a unit ability:"
        text="You may reroll any of those dice."
      />,
    );
    const windows = container.querySelectorAll("b");

    expect(windows).toHaveLength(1);
    expect(windows[0].textContent?.trim()).toBe("After you roll dice for a unit ability:");
    expect(windows[0].classList.contains(styles.window)).toBe(true);
    expect(container.textContent).toContain("You may reroll any of those dice.");
  });

  it("does not print the header window again when the text opens with it", () => {
    const { container } = render(
      <RulesText
        timing="When you gain this card"
        text="When you gain this card, gain 1 victory point."
      />,
    );
    const marked = [...container.querySelectorAll("b")];

    expect(marked).toHaveLength(1);
    expect(marked[0].textContent).toBe("When you gain this card,");
    expect(count(container.textContent ?? "", "When you gain this card")).toBe(1);
  });

  it("keeps a prose label with a colon out of the window style", () => {
    const { container } = render(
      <RulesText text="Action cards are adjusted as follows:" />,
    );

    expect(container.querySelectorAll("b")).toHaveLength(0);
    expect(container.textContent).toBe("Action cards are adjusted as follows:");
  });

  it("leaves the prose of a card that prints a header window alone", () => {
    // Bunker: `window` = "At the start of an invasion", text opening with another timing phrase.
    const { container } = render(
      <RulesText
        timing="At the start of an invasion"
        text="During this invasion, apply -4 to the result of each BOMBARDMENT roll against planets you control."
      />,
    );
    const bold = [...container.querySelectorAll("b")];

    expect(bold).toHaveLength(1);
    expect(bold[0].classList.contains(styles.window)).toBe(true);
    expect(container.querySelectorAll(`.${styles.clause}`)).toHaveLength(0);
    expect(container.textContent).toContain(
      "During this invasion, apply -4 to the result of each BOMBARDMENT roll",
    );
  });
});
