import { afterEach, describe, expect, it } from "vitest";
import { getPlanetData } from "./planets";
import { setVariantData, variantGeneration } from "./variantData";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

// T-0602: the lookup applies the game's variant planet overlay (PAX / Discordant Stars
// legendary planets) without breaking referential stability in render paths.
afterEach(() => setVariantData(null));

function domnaPayload() {
  return {
    variants: [PAX_CONTENT_SET],
    badges: {},
    entries: {
      planets: {
        // Fields copied from assets/planets/domna.json; in a PAX game this entry arrives
        // with `/variant-data` because the static mirror only has official sources.
        domna: {
          id: "domna",
          tileId: "d104",
          name: "Domna",
          aliases: ["domna", "dom"],
          resources: 2,
          influence: 1,
          planetType: "HAZARDOUS",
          legendaryAbilityName: "Fractal Gate",
          legendaryAbilityText:
            "You may exhaust this card at the end of your turn to remove 1 of your ships from the game board and place that unit in an adjacent system that does not contain another player's ships.",
          source: "uncharted_space",
        },
      },
    },
    decks: {},
  };
}

describe("getPlanetData with variant data (T-0602)", () => {
  it("does not resolve a DS-only planet without variant data", () => {
    expect(getPlanetData("domna")).toBeUndefined();
  });

  it("resolves a DS planet and its legendary ability from the variant payload", () => {
    setVariantData(domnaPayload());
    const domna = getPlanetData("domna");
    expect(domna?.name).toBe("Domna");
    expect(domna?.legendaryAbilityName).toBe("Fractal Gate");
    expect(domna?.legendaryAbilityText).toContain("remove 1 of your ships");
  });

  it("returns the same object per id until setVariantData runs again", () => {
    setVariantData(domnaPayload());
    const first = getPlanetData("domna");
    expect(getPlanetData("domna")).toBe(first);
    // Official planets without a variant entry keep their static object too.
    expect(getPlanetData("mr")).toBe(getPlanetData("mr"));

    setVariantData(domnaPayload());
    expect(getPlanetData("domna")).not.toBe(first);
    expect(getPlanetData("domna")?.legendaryAbilityName).toBe("Fractal Gate");
  });

  it("keeps the generation and memo when the same payload reference is applied again", () => {
    const payload = domnaPayload();
    setVariantData(payload);
    const generation = variantGeneration();
    const first = getPlanetData("domna");

    // React Query applies cached data on every render with the same object reference.
    setVariantData(payload);
    expect(variantGeneration()).toBe(generation);
    expect(getPlanetData("domna")).toBe(first);
  });

  it("falls back to the base planet when the variant payload is cleared", () => {
    setVariantData(domnaPayload());
    expect(getPlanetData("mr")?.name).toBe("Mecatol Rex");
    setVariantData(null);
    expect(getPlanetData("domna")).toBeUndefined();
    expect(getPlanetData("mr")?.name).toBe("Mecatol Rex");
  });
});
