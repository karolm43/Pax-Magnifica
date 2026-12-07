import { afterEach, describe, expect, it } from "vitest";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { setVariantData } from "@/entities/lookup/variantData";
import { CARD_LORE, type LoreKind } from "./cardLore";
import { lookupCardLore, lookupLoreOr } from "./lookupLore";
import { PAX_LORE } from "./paxLore";
import { typeset } from "./typography";

const KINDS = Object.keys(PAX_LORE) as LoreKind[];

/** The current game is a PAX 1.0 game (the front reads `decks.content_set` from `variants`). */
function paxGame(): void {
  setVariantData({ variants: [PAX_CONTENT_SET], badges: {}, entries: {}, decks: {} });
}

/** `[kind, id, text]` of every non-empty `paxLore` entry. */
function filledPaxLore(): [LoreKind, string, string][] {
  const out: [LoreKind, string, string][] = [];
  for (const kind of KINDS) {
    for (const [id, text] of Object.entries(PAX_LORE[kind])) {
      if (text.trim()) out.push([kind, id, text]);
    }
  }
  return out;
}

afterEach(() => setVariantData(null));

describe("paxLore", () => {
  it("a PAX game shows the paxLore text over cardLore", () => {
    const filled = filledPaxLore();
    expect(filled.length).toBeGreaterThan(0);
    paxGame();
    for (const [kind, id, text] of filled) {
      expect(lookupCardLore(kind, id)).toBe(typeset(text.trim()));
    }
  });

  it("an official game ignores paxLore", () => {
    for (const [kind, id, text] of filledPaxLore()) {
      expect(lookupCardLore(kind, id)).not.toBe(typeset(text.trim()));
      expect(CARD_LORE[kind][id]).not.toBe(text);
    }
  });

  it("a card with no PAX slot falls back to the cardLore text", () => {
    expect(PAX_LORE.agenda).not.toHaveProperty("revolution");
    paxGame();
    expect(lookupCardLore("agenda", "revolution")).toBe(
      typeset(CARD_LORE.agenda["revolution"].trim()),
    );
  });

  it("every PAX-only card has its own slot to write into", () => {
    for (const id of [
      "absol_luxarchtreatise",
      "absol_plenaryorbital",
      "absol_syncretone",
      "absol_tyrantslament",
    ]) {
      expect(PAX_LORE.relic).toHaveProperty(id);
    }
    for (const id of [
      "absol_affirmation",
      "absol_emergency1",
      "absol_emergency2",
      "absol_emergency3",
      "absol_emergency4",
      "absol_pax",
    ]) {
      expect(PAX_LORE.agenda).toHaveProperty(id);
    }
    for (const id of ["plenaryorbital", "tyrantslament"]) {
      expect(PAX_LORE.unit).toHaveProperty(id);
    }
    expect(PAX_LORE.technology).toHaveProperty("absol_techquantumcore");
  });

  it("lookupLoreOr reads paxLore before the game-data fallback", () => {
    const text = PAX_LORE.relic["lightrailordnance"];
    expect(text.trim()).not.toBe("");
    paxGame();
    expect(lookupLoreOr("relic", "lightrailordnance", "data flavour")).toBe(typeset(text.trim()));
  });
});
