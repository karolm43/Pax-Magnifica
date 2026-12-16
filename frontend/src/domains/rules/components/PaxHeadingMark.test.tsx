/**
 * PAX mark on a rules heading (T-0188, T-0195): every heading taken from `docs/rules_pax/`
 * carries the same gold seal, with or without the variant payload; an official topic has none.
 */

import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { PAX_CONTENT_SET, PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { setVariantData } from "@/entities/lookup/variantData";
import { MarkdownView } from "@/domains/rules/components/MarkdownView";
import { PaxHeadingMark } from "@/domains/rules/components/PaxHeadingMark";

afterEach(() => setVariantData(null));

const NO_SLUGS = new Set<string>();

describe("PaxHeadingMark", () => {
  it("renders the gold seal even without variant data", () => {
    setVariantData(null);
    render(<PaxHeadingMark />);

    const mark = screen.getByRole("img", { name: `${PAX_VERSION_LABEL} ruling` });
    expect(mark).toBeVisible();
    expect(mark.querySelector("svg [data-part='hex']")).not.toBeNull();
    // The plain seal: no dashed "text-only" hint — a heading is always ours.
    expect(mark).not.toHaveAttribute("data-text-only");
  });

  it("keeps the same seal when a variant payload is loaded", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: { relics: { absol_dominusorb: { alias: "absol_dominusorb", pax_status: "text-only" } } },
      decks: {},
    });
    render(<PaxHeadingMark />);

    expect(
      screen.getByRole("img", { name: `${PAX_VERSION_LABEL} ruling` }),
    ).not.toHaveAttribute("data-text-only");
    expect(screen.queryByRole("img", { name: /Changed by PAX/ })).toBeNull();
  });
});

describe("MarkdownView PAX headings", () => {
  const MARKDOWN = "## Dominus Orb\n\n- A PAX ruling.\n\n## Neuraloop\n\n- An official ruling.\n";

  it("marks only the headings listed as PAX", () => {
    render(
      <MarkdownView
        markdown={MARKDOWN}
        knownSlugs={NO_SLUGS}
        paxHeadings={[
          { heading: "Dominus Orb", category: "relics", id: "absol_dominusorb" },
        ]}
      />,
    );

    const headings = screen.getAllByRole("heading", { level: 2 });
    expect(headings[0]).toHaveTextContent("Dominus Orb");
    expect(headings[0]).toContainElement(
      screen.getByRole("img", { name: `${PAX_VERSION_LABEL} ruling` }),
    );
    expect(headings[1]).toHaveTextContent("Neuraloop");
    expect(headings[1].querySelector("img, [role='img']")).toBeNull();
  });

  it("adds no mark in an official topic (no PAX headings)", () => {
    render(<MarkdownView markdown={MARKDOWN} knownSlugs={NO_SLUGS} />);

    expect(screen.queryByRole("img", { name: `${PAX_VERSION_LABEL} ruling` })).toBeNull();
  });
});
