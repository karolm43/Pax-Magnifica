import { render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { LeaderData } from "./types";
import { setVariantData } from "@/entities/lookup/variantData";
import { LeaderDetailsCard } from "@/domains/cards/components/LeaderDetailsCard";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

// T-0228: three PAX Black Spectrum leaders print no timing window (`abilityWindow: null` in
// `assets/data/leaders/black_spectrum.json`). The type is `string | null`; the card must render
// without an empty label and without the literal "null". The compiler guard lives in the type.
const noWindow: LeaderData = {
  id: "bsp_solcommander",
  faction: "sol",
  type: "commander",
  name: "Claire Gibson",
  title: "Voice of the People",
  abilityWindow: null,
  abilityText:
    "During the Move Ships step, your ships may transport infantry from systems containing your command tokens.",
  unlockCondition: "Control planets that have a combined total of at least 12 resources.",
  source: "black_spectrum",
};

afterEach(() => setVariantData(null));

describe("LeaderData.abilityWindow", () => {
  it("a leader without a printed window renders its card text cleanly", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: { black_spectrum: "BSP" },
      entries: {
        leaders: {
          bsp_solcommander: noWindow as unknown as Record<string, unknown>,
        },
      },
      decks: {},
    });

    const { container } = render(<LeaderDetailsCard leaderId="bsp_solcommander" />);
    expect(container.textContent).toContain("During the Move Ships step");
    expect(container.textContent).not.toContain("null");
  });
});
