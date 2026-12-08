import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ActionCardDetailsCard } from "./ActionCardDetailsCard";
import { AbilitySection } from "./UnitDetailsCard/UnitDetailsSections";
import cardStyles from "@/shared/ui/DetailsCard/DetailsCard.module.css";
import unitStyles from "./UnitDetailsCard/UnitDetailsCard.module.css";

/*
 * T-0232 fix round: prose timing is marked only where the component prints no window field of its
 * own. An action card prints its window as the section label, so its body stays prose (Bunker);
 * a unit has no window field, so the timing that opens its ability is the window.
 */
describe("body timing windows", () => {
  it("leaves Bunker's body alone - the card prints its window as the section label", () => {
    const { container } = render(<ActionCardDetailsCard actionCardId="bunker" />);
    const labels = [...container.querySelectorAll("span")].filter((span) =>
      span.classList.contains(cardStyles.label),
    );

    expect(labels.map((label) => label.textContent)).toContain("At the start of an invasion");
    expect(container.querySelectorAll(`.${cardStyles.clause}`)).toHaveLength(0);
    expect(container.textContent).toContain(
      "During this invasion, apply -4 to the result of each BOMBARDMENT roll against planets you control.",
    );
  });

  it("marks the timing that opens a unit ability", () => {
    const ability =
      "After this unit is destroyed, roll 1 die. If the result is 6 or greater, place the unit on this card.";
    const { container } = render(<AbilitySection ability={ability} />);
    const bold = [...container.querySelectorAll("b")];

    expect(bold).toHaveLength(1);
    expect(bold[0].textContent).toBe("After this unit is destroyed,");
    expect(bold[0].classList.contains(unitStyles.abilityClause)).toBe(true);
    // The clause runs on in its own sentence, in the same block.
    expect(container.textContent).toContain(
      "After this unit is destroyed, roll 1 die. If the result is 6 or greater",
    );
  });
});
