/*
 * Generic technologies in the Components library: a PAX-changed technology (including a
 * unit-upgrade technology, which is the "basic unit" card the library lists) carries the same
 * PAX mark as every other changed card (user report 2026-12-07).
 */
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { setVariantData, type VariantPayload } from "@/entities/lookup/variantData";
import { GeneralTechCatalog } from "./GeneralTechCatalog";

const PAX = (entries: VariantPayload["entries"]): void =>
  setVariantData({
    variants: [PAX_CONTENT_SET],
    badges: {},
    entries,
    decks: {},
  });

afterEach(() => {
  setVariantData(null);
  cleanup();
});

describe("GeneralTechCatalog - PAX mark on changed technologies", () => {
  it("marks a PAX-changed tech and leaves an unchanged one unmarked", () => {
    PAX({
      technologies: {
        st: { alias: "st", name: "Transit Diodes (PAX)", text: "PAX text." },
      },
    });

    render(<GeneralTechCatalog technologyDeck={["st", "nm"]} playerData={[]} />);

    const changed = screen
      .getByText("Transit Diodes (PAX)")
      .closest("[data-k]") as HTMLElement;
    expect(
      within(changed).getByRole("img", { name: "Changed by PAX" }),
    ).toBeTruthy();

    const official = screen
      .getByText("Neural Motivator")
      .closest("[data-k]") as HTMLElement;
    expect(
      within(official).queryByRole("img", { name: "Changed by PAX" }),
    ).toBeNull();

    // Only the one changed tech is marked in the whole catalog.
    expect(screen.getAllByRole("img", { name: "Changed by PAX" })).toHaveLength(1);
  });

  it("marks a PAX-changed unit upgrade", () => {
    PAX({
      technologies: {
        inf2: { alias: "inf2", name: "Infantry II (PAX)", text: "PAX text." },
      },
    });

    render(<GeneralTechCatalog technologyDeck={["inf2"]} playerData={[]} />);

    const changed = screen
      .getByText("Infantry II (PAX)")
      .closest("[data-k]") as HTMLElement;
    expect(
      within(changed).getByRole("img", { name: "Changed by PAX" }),
    ).toBeTruthy();
  });
});
