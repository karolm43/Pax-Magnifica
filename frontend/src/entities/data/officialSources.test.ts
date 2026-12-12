import { afterEach, describe, expect, it } from "vitest";
import {
  isInActiveDeck,
  isInGameDeck,
  isOfficialSource,
  isPaxGame,
  PAX_CONTENT_SET,
} from "./officialSources";
import { actionCardPool, relicPool } from "@/domains/cards/model/cardPoolBrowser";
import { setVariantData, withVariant } from "@/entities/lookup/variantData";
import { getTechData } from "@/entities/lookup/tech";

function poolAliases(groups: ReturnType<typeof relicPool>): string[] {
  return groups.flatMap((g) => g.entries.map((e) => e.alias));
}

afterEach(() => setVariantData(null));

describe("official sources and the PAX content set", () => {
  it("recognises a PAX game from the card pool", () => {
    expect(isPaxGame({ variants: [PAX_CONTENT_SET] })).toBe(true);
    expect(isPaxGame({ variants: [] })).toBe(false);
    expect(isPaxGame(undefined)).toBe(false);
  });

  it("keeps only the official sources outside the active decks", () => {
    expect(isOfficialSource("base")).toBe(true);
    expect(isOfficialSource("absol")).toBe(false);
    expect(isInActiveDeck("agenda", "rep_govt")).toBe(true);
  });

  it("errata z backendu podmienia tekst komponentu pod oficjalnym id", () => {
    const official = getTechData("st");
    expect(official).toBeDefined();
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: { black_spectrum: "BSP" },
      entries: {
        technologies: { st: { alias: "st", text: "PAX text", variantSource: "black_spectrum" } },
      },
      decks: {},
    });
    expect(getTechData("st")?.text).toBe("PAX text");
    expect(getTechData("st")?.name).toBe(official?.name);
    expect(withVariant("relics", "codex", undefined)).toBeUndefined();
  });

  it("talia PAX: pula = karty z backendu, także nowe spoza danych frontu", () => {
    const official = poolAliases(relicPool());
    expect(official.some((a) => a.startsWith("absol_"))).toBe(false);
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: {
        action_cards: {
          pax_new: { alias: "pax_new", name: "Brand New", text: "x", source: "black_spectrum" },
        },
        // Absol relics are not in the (official-only) frontend mirrors; in a PAX
        // game their data arrives with the variant payload, as here.
        relics: {
          absol_codex: { alias: "absol_codex", name: "The Codex", text: "x", source: "absol" },
        },
      },
      decks: { relic: ["absol_codex"], actionCard: ["pax_new", "sabotage1"] },
    });
    expect(poolAliases(relicPool())).toEqual(["absol_codex"]);
    expect(poolAliases(actionCardPool())).toContain("pax_new");
    expect(isInGameDeck("relic", "codex", "pok")).toBe(false);
  });
});
