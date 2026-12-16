import { render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { LeaderData } from "@/entities/data/types";
import { setVariantData } from "@/entities/lookup/variantData";
import cardStyles from "@/shared/ui/DetailsCard/DetailsCard.module.css";
import { LeaderDetailsCard } from "./LeaderDetailsCard";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

/*
 * T-0232: the dossier prints every timing window in its own window style - the section label's ink.
 * A PAX card may repeat its header window inside the text (Trrakan) or carry no header at all
 * (Elder Qanoj, 2RAM, Claire Gibson; T-0210), so the window must come from the text, once.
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

const trakkan: LeaderData = {
  id: "bsp_argentcommander",
  faction: "argent",
  type: "commander",
  name: "Trrakan Aun Zulok",
  title: "Sabotage Artist",
  abilityWindow: TRAKKAN_WINDOW,
  abilityText: TRAKKAN_TEXT,
  unlockCondition: "Have 3 space docks on the game board.",
  source: "black_spectrum",
};

const elderQanoj: LeaderData = {
  id: "bsp_xxchacommander",
  faction: "xxcha",
  type: "commander",
  name: "Elder Qanoj",
  title: "Elder of the Order",
  abilityWindow: null,
  abilityText: ELDER_TEXT,
  unlockCondition: "Have 3 relics.",
  source: "black_spectrum",
};

const twoRam: LeaderData = {
  id: "bsp_l1z1xcommander",
  faction: "l1z1x",
  type: "commander",
  name: "2RAM",
  title: "Integrated Systems Engineer",
  abilityWindow: null,
  abilityText: TWO_RAM_TEXT,
  unlockCondition: "Have 4 dreadnoughts on the game board.",
  source: "black_spectrum",
};

const claire: LeaderData = {
  id: "bsp_solcommander",
  faction: "sol",
  type: "commander",
  name: "Claire Gibson",
  title: "Voice of the People",
  abilityWindow: null,
  abilityText: CLAIRE_TEXT,
  unlockCondition: "Control planets that have a combined total of at least 12 resources.",
  source: "black_spectrum",
};

const count = (haystack: string, needle: string) =>
  haystack.split(needle).length - 1;

/** A window printed on its own line inside a section body. */
const windowLines = (container: HTMLElement) =>
  [...container.querySelectorAll("p")].filter((line) =>
    line.classList.contains(cardStyles.label),
  );

/** The section titles (the header window of a card that has one). */
const labels = (container: HTMLElement) =>
  [...container.querySelectorAll("span")].filter((span) =>
    span.classList.contains(cardStyles.label),
  );

const clauses = (container: HTMLElement) =>
  [...container.querySelectorAll("b")].filter((bold) =>
    bold.classList.contains(cardStyles.clause),
  );

afterEach(() => setVariantData(null));

function showPax(entries: Record<string, LeaderData>) {
  setVariantData({
    variants: [PAX_CONTENT_SET],
    badges: { black_spectrum: "BSP" },
    entries: {
      leaders: Object.fromEntries(
        Object.entries(entries).map(([id, data]) => [
          id,
          data as unknown as Record<string, unknown>,
        ]),
      ),
    },
    decks: {},
  });
}

describe("leader dossier timing windows", () => {
  it("prints Trrakan's window once, inside the text", () => {
    showPax({ bsp_argentcommander: trakkan });
    const { container } = render(
      <LeaderDetailsCard leaderId="bsp_argentcommander" />,
    );

    expect(count(container.textContent ?? "", TRAKKAN_WINDOW)).toBe(1);
    expect(windowLines(container)).toHaveLength(1);
    expect(windowLines(container)[0].textContent?.trim()).toBe(TRAKKAN_WINDOW);
    expect(labels(container).some((label) => label.textContent === TRAKKAN_WINDOW)).toBe(false);
    expect(container.textContent).toContain("You may choose 1 of those units");
  });

  it("prints Elder Qanoj's window from the text although the card has no window field", () => {
    showPax({ bsp_xxchacommander: elderQanoj });
    const { container } = render(
      <LeaderDetailsCard leaderId="bsp_xxchacommander" />,
    );

    expect(count(container.textContent ?? "", ELDER_WINDOW)).toBe(1);
    expect(windowLines(container)).toHaveLength(1);
    expect(windowLines(container)[0].textContent?.trim()).toBe(ELDER_WINDOW);
    expect(container.textContent).not.toContain("null");
  });

  it("marks 2RAM's prose timing clause in the section label's ink", () => {
    showPax({ bsp_l1z1xcommander: twoRam });
    const { container } = render(
      <LeaderDetailsCard leaderId="bsp_l1z1xcommander" />,
    );

    const [clause] = clauses(container);
    expect(clauses(container)).toHaveLength(1);
    expect(clause.textContent).toBe("At the start of a space combat,");
    // The label's colour in the body face - not the label (uppercase, display font, label size).
    expect(clause.classList.contains(cardStyles.label)).toBe(false);
    // The clause stays inside its own paragraph; the sentence runs on after it.
    const paragraph = clause.closest("p");
    expect(paragraph?.classList.contains(cardStyles.text)).toBe(true);
    expect(paragraph?.textContent).toContain(
      "At the start of a space combat, if the number of planets in the active system",
    );
    expect(windowLines(container)).toHaveLength(0);
  });

  it("marks both of Claire Gibson's prose timing clauses", () => {
    showPax({ bsp_solcommander: claire });
    const { container } = render(<LeaderDetailsCard leaderId="bsp_solcommander" />);

    expect(clauses(container).map((clause) => clause.textContent)).toEqual([
      "During the Move Ships step,",
      "When you are the defender",
    ]);
  });

  it("prints an in-text window in the same class as the section title", () => {
    showPax({ bsp_argentcommander: trakkan });
    const pax = render(<LeaderDetailsCard leaderId="bsp_argentcommander" />);
    const inText = windowLines(pax.container)[0];
    pax.unmount();

    const official = render(<LeaderDetailsCard leaderId="jolnarcommander" />);
    const title = labels(official.container).find(
      (label) => label.textContent === "After you roll dice for a unit ability:",
    );

    // One style: the dossier's own `label`, which is what the header window is printed in.
    expect(title).toBeDefined();
    expect(title?.classList.contains(cardStyles.label)).toBe(true);
    expect(inText.classList.contains(cardStyles.label)).toBe(true);
  });

  it("keeps an official card's single window as the section label", () => {
    const window = "After you roll dice for a unit ability:";
    const { container } = render(<LeaderDetailsCard leaderId="jolnarcommander" />);

    expect(count(container.textContent ?? "", window)).toBe(1);
    expect(labels(container).map((label) => label.textContent)).toContain(window);
    expect(windowLines(container)).toHaveLength(0);
    expect(container.textContent).toContain("You may reroll any of those dice.");
  });
});
