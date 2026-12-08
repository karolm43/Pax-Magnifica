import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TimingText } from "./TimingText";

/*
 * T-0232 fix round: an inline renderer (no `display: block` on the window) keeps the separator
 * around a window - "…abilities.\n\nWhen 1 or more…: You may choose…", never "…abilities.When…".
 * The fixtures are the PAX texts the engine sends (black_spectrum.json).
 */
const TRAKKAN_WINDOW =
  "When 1 or more of your units make a roll for a unit ability:";
const TRAKKAN_TEXT = [
  "Your units in systems that contain your command tokens and are adjacent to the active system can make rolls for their unit abilities.",
  "",
  TRAKKAN_WINDOW,
  "You may choose 1 of those units to roll 1 additional die.",
].join("\n");

const TWO_RAM_TEXT = [
  "Game effects cannot prevent you from using BOMBARDMENT.",
  "",
  "At the start of a space combat, if the number of planets in the active system is equal to or greater than the number of your dreadnoughts in that system, choose 1 of them to roll 1 additional die.",
].join("\n");

const flat = (element: HTMLElement) => element.textContent ?? "";

describe("TimingText", () => {
  it("keeps the break before a window and the space after it", () => {
    const { container } = render(<TimingText text={TRAKKAN_TEXT} />);
    const text = flat(container);

    expect(text).toMatch(/their unit abilities\.\s+When 1 or more of your units make a roll/);
    expect(text).toMatch(/for a unit ability:\s+You may choose 1 of those units/);
  });

  it("keeps the paragraph break before a leading clause", () => {
    const { container } = render(<TimingText text={TWO_RAM_TEXT} />);

    expect(flat(container)).toMatch(/from using BOMBARDMENT\.\s+At the start of a space combat,/);
  });

  it("marks a window in the caller's class and a clause in its own", () => {
    const { container } = render(
      <TimingText text={TRAKKAN_TEXT} windowClassName="window" clauseClassName="clause" />,
    );
    const bold = container.querySelector("b");

    expect(bold?.className).toBe("window");
    expect(bold?.textContent?.trim()).toBe(TRAKKAN_WINDOW);
  });
});
