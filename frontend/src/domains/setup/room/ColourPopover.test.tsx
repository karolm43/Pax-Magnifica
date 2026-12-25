/*
 * The colour picker of a seat (T-0474, reworked T-0924): the fleet preview sized by
 * `--unit-fit` on its container, the faction's suggested colours first under it with
 * the same wording in every swatch tooltip, one line explaining the missing block
 * when no faction is chosen, and no block allowed to shrink below its content.
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { FactionInfo } from "@/api/useNewGame";
import { ColourPopover } from "./ColourPopover";

const HACAN = {
  id: "hacan",
  name: "The Emirates of Hacan",
  preferred_colours: ["ylw", "blu"],
} as unknown as FactionInfo;

const css = readFileSync(resolve(__dirname, "ColourPopover.module.css"), "utf8");

describe("ColourPopover", () => {
  it("the preview is one --unit-fit row right above the suggested colours", () => {
    render(
      <ColourPopover
        alias="red"
        faction={HACAN}
        colourOwners={new Map([["ylw", 3]])}
        onPick={() => undefined}
      />,
    );

    const preview = screen.getByLabelText("Unit preview");
    const heading = screen.getByRole("heading", {
      name: "Suggested for The Emirates of Hacan",
    });
    // Sized by the container, not by natural sprite dimensions: the sprites are
    // scaled sprites (no inline width/height) so `--unit-fit` can shrink them.
    expect(preview.style.getPropertyValue("--unit-fit")).toBe("34px");
    const sprites = preview.querySelectorAll<HTMLElement>(".unit-sprite");
    expect(sprites.length).toBeGreaterThan(0);
    for (const sprite of sprites) {
      expect(sprite.style.width).toBe("");
      expect(sprite.style.height).toBe("");
    }
    // Directly under the preview: no block in between.
    expect(preview.nextElementSibling).toBe(heading.parentElement);

    // The suggested swatch keeps the holder's seat number and the same wording in
    // its tooltip; the palette's own Yellow swatch says the same thing.
    const suggested = within(
      screen.getByRole("radiogroup", { name: "Suggested colors" }),
    );
    const yellowSuggested = suggested.getByRole("radio", { name: /Yellow/ });
    const tooltip = "Yellow · suggested for The Emirates of Hacan · swap with seat 3";
    expect(yellowSuggested).toHaveAccessibleName(tooltip);
    expect(yellowSuggested).toHaveAttribute("title", tooltip);
    expect(yellowSuggested).toHaveTextContent("3");

    const yellowEverywhere = screen.getAllByRole("radio", { name: /Yellow/ });
    expect(yellowEverywhere).toHaveLength(2);
    for (const swatch of yellowEverywhere) {
      expect(swatch.getAttribute("title")).toContain(
        "suggested for The Emirates of Hacan",
      );
    }
  });

  it("picking a colour reports it, taken or free", async () => {
    const onPick = vi.fn();
    render(
      <ColourPopover
        alias="red"
        faction={HACAN}
        colourOwners={new Map([["ylw", 2]])}
        onPick={onPick}
      />,
    );
    const user = userEvent.setup();
    await user.click(
      within(screen.getByRole("radiogroup", { name: "Suggested colors" })).getByRole(
        "radio",
        { name: /Yellow/ },
      ),
    );
    expect(onPick).toHaveBeenCalledWith("ylw");
  });

  it("without a faction one line says suggested colours come with a faction", () => {
    render(
      <ColourPopover
        alias="red"
        faction={undefined}
        colourOwners={new Map()}
        onPick={() => undefined}
      />,
    );
    expect(screen.queryByRole("heading", { name: /Suggested for/ })).toBeNull();
    expect(
      screen.getByText(
        "Suggested colours come with a faction — pick one for this seat to see them.",
      ),
    ).toBeTruthy();
    // The palette itself still lists every colour.
    expect(screen.getByRole("radiogroup", { name: "Standard colors" })).toBeTruthy();
  });

  it("no block of the popover may shrink below its content or wrap the preview", () => {
    expect(css).toMatch(/\.popover > \*\s*{[^}]*flex:\s*0 0 auto/s);
    const unitRow = css.match(/\.unitRow\s*{([^}]*)}/)?.[1] ?? "";
    expect(unitRow).toContain("nowrap");
    expect(unitRow).not.toContain("min-height");
  });
});
