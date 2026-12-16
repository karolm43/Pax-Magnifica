import { afterEach, describe, expect, it } from "vitest";
import type { Leader } from "@/entities/data/types";
import { getAllianceCommander } from "./leaders";
import { setVariantData } from "./variantData";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

// In PAX the Black Spectrum commander is an in-place errata of the official id, so the Alliance
// card must show the owner's BSP commander text from `/variant-data` (R67.6).
const PAX_LETNEV_COMMANDER = {
  id: "letnevcommander",
  faction: "letnev",
  type: "commander",
  name: "Rear Admiral Farran",
  title: "Sector XVIII Viceroy",
  abilityWindow: "After 1 of your units uses SUSTAIN DAMAGE:",
  abilityText: "At the start of a space combat: place trade goods on this card.",
  unlockCondition: "Have 5 non-fighter ships in 1 system.",
  source: "black_spectrum",
  variantSource: "black_spectrum",
};

const commanderInPlay: Leader = {
  id: "letnevcommander",
  type: "commander",
  tgCount: 0,
  exhausted: false,
  locked: false,
  active: true,
};

afterEach(() => setVariantData(null));

describe("Alliance card commander in PAX", () => {
  it("shows the owner's Black Spectrum commander over the official text", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: { black_spectrum: "BSP" },
      entries: { leaders: { letnevcommander: PAX_LETNEV_COMMANDER } },
      decks: {},
    });

    const fromPlay = getAllianceCommander("letnev", [commanderInPlay]);
    expect(fromPlay?.id).toBe("letnevcommander");
    expect(fromPlay?.abilityText).toBe(PAX_LETNEV_COMMANDER.abilityText);
    expect(fromPlay?.source).toBe("black_spectrum");

    // Without an in-play leader the faction fallback resolves the same errata.
    expect(getAllianceCommander("letnev")?.abilityText).toBe(
      PAX_LETNEV_COMMANDER.abilityText,
    );
  });
});
