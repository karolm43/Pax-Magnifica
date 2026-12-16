import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { setVariantData } from "@/entities/lookup/variantData";
import {
  PlanetAttachmentStrip,
  PlanetCardCore,
  buildPlanetCardModel,
} from ".";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

afterEach(() => setVariantData(null));

describe("PlanetAttachmentStrip", () => {
  it("pokazuje żeton attachmentu z nazwą i skipem w opisie", () => {
    render(<PlanetAttachmentStrip attachments={["biotic"]} />);
    const strip = screen.getByRole("img", {
      name: /Attachments: Biotic Research Facility/,
    });
    expect(strip.getAttribute("title")).toContain("biotic skip");
    expect(strip.querySelectorAll("img")).toHaveLength(1);
  });

  it("bez attachmentów nic nie renderuje", () => {
    const { container } = render(<PlanetAttachmentStrip attachments={[]} />);
    expect(container.firstChild).toBeNull();
  });
});

describe("PlanetCardCore", () => {
  it("nagłówek panelu pokazuje nazwę, wartości i stan planety", () => {
    const model = buildPlanetCardModel("faunus", { isExhausted: true });
    if (!model) throw new Error("missing planet fixture");

    render(<PlanetCardCore model={model} aside={<span>Shield</span>} />);

    expect(screen.getByText("Faunus")).toBeTruthy();
    expect(screen.getByText(/1 res · 3 inf/)).toBeTruthy();
    expect(screen.getByText("Uncontrolled")).toBeTruthy();
    expect(screen.getByText("Exhausted")).toBeTruthy();
    expect(screen.getByText("Shield")).toBeTruthy();
  });

  it("planeta z legendarną zdolnością dostaje znacznik Legendary", () => {
    const model = buildPlanetCardModel("avernus");
    if (!model) throw new Error("missing planet fixture");

    render(<PlanetCardCore model={model} />);

    expect(screen.getByText("Legendary")).toBeTruthy();
  });

  it("relikt jako karta planety (The Triad) renderuje się z nazwą i żywą wartością", () => {
    const model = buildPlanetCardModel("relic:thetriad", {
      values: { resources: 5, influence: 5 },
      isExhausted: true,
    });
    if (!model) throw new Error("missing pseudo-planet model");

    render(<PlanetCardCore model={model} />);

    expect(model.isPseudoPlanet).toBe(true);
    expect(screen.getByText("The Triad")).toBeTruthy();
    expect(screen.getByText(/5 res · 5 inf/)).toBeTruthy();
    expect(screen.getByText("Exhausted")).toBeTruthy();
  });

  it("głosujący-only pseudo-planeta (Syncretone) pokazuje tylko wpływ", () => {
    // The Absol Syncretone is not in the (official-only) frontend mirrors; in a PAX
    // game its entry arrives with `/variant-data`, as here (T-0405).
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: {
        relics: {
          absol_syncretone: {
            alias: "absol_syncretone",
            name: "The Syncretone",
            text: "x",
            source: "absol",
          },
        },
      },
      decks: {},
    });
    const model = buildPlanetCardModel("relic:absol_syncretone", {
      values: { influence: 4 },
    });
    if (!model) throw new Error("missing vote-only pseudo-planet model");

    expect(model.influenceOnly).toBe(true);
    render(<PlanetCardCore model={model} />);

    expect(screen.getByText("The Syncretone")).toBeTruthy();
    expect(screen.getByText(/4 inf/)).toBeTruthy();
    expect(screen.queryByText(/res/)).toBeNull();
  });
});
