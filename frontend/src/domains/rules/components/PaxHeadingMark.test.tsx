/**
 * PAX mark on a rules heading (T-0188): a section taken from `docs/rules_pax/` is marked
 * next to its heading, an official topic has no mark at all.
 */

import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { setVariantData } from "@/entities/lookup/variantData";
import { MarkdownView } from "@/domains/rules/components/MarkdownView";
import { PaxHeadingMark } from "@/domains/rules/components/PaxHeadingMark";
import type { PaxHeading } from "@/domains/rules/types";

afterEach(() => setVariantData(null));

const withPaxCard = (category: string, id: string) =>
  setVariantData({
    variants: [PAX_CONTENT_SET],
    badges: {},
    entries: { [category]: { [id]: { alias: id } } },
    decks: {},
  });

const NO_SLUGS = new Set<string>();

const CARD_HEADING: PaxHeading = {
  heading: "Dominus Orb",
  category: "relics",
  id: "absol_dominusorb",
};

describe("PaxHeadingMark", () => {
  it("uses the card mark when the heading names a PAX card", () => {
    withPaxCard("relics", "absol_dominusorb");
    render(<PaxHeadingMark mark={CARD_HEADING} />);

    const mark = screen.getByRole("img", { name: "Changed by PAX" });
    expect(mark.querySelector("svg [data-part='hex']")).not.toBeNull();
  });

  it("marks a section with no card (general ruling) with the PAX icon", () => {
    render(
      <PaxHeadingMark
        mark={{ heading: "Relics (general)", category: null, id: null }}
      />,
    );

    expect(screen.getByRole("img", { name: "PAX 1.0 ruling" })).toBeVisible();
    expect(screen.queryByRole("img", { name: /Changed by PAX/ })).toBeNull();
  });

  it("falls back to the icon when the named card has no PAX variant entry", () => {
    setVariantData({ variants: [], badges: {}, entries: {}, decks: {} });
    render(<PaxHeadingMark mark={CARD_HEADING} />);

    expect(screen.getByRole("img", { name: "PAX 1.0 ruling" })).toBeVisible();
  });
});

describe("MarkdownView PAX headings", () => {
  const MARKDOWN = "## Dominus Orb\n\n- A PAX ruling.\n\n## Neuraloop\n\n- An official ruling.\n";

  it("marks only the headings listed as PAX", () => {
    withPaxCard("relics", "absol_dominusorb");
    render(
      <MarkdownView
        markdown={MARKDOWN}
        knownSlugs={NO_SLUGS}
        paxHeadings={[CARD_HEADING]}
      />,
    );

    const headings = screen.getAllByRole("heading", { level: 2 });
    expect(headings[0]).toHaveTextContent("Dominus Orb");
    expect(headings[0]).toContainElement(
      screen.getByRole("img", { name: "Changed by PAX" }),
    );
    expect(headings[1]).toHaveTextContent("Neuraloop");
    expect(headings[1].querySelector("img, [role='img']")).toBeNull();
  });

  it("adds no mark in an official topic (no PAX headings)", () => {
    render(<MarkdownView markdown={MARKDOWN} knownSlugs={NO_SLUGS} />);

    expect(screen.queryByRole("img", { name: "PAX 1.0 ruling" })).toBeNull();
    expect(screen.queryByRole("img", { name: /Changed by PAX/ })).toBeNull();
  });
});
