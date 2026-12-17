import { describe, expect, it } from "vitest";
import {
  abilities,
  breakthroughs,
  factions,
  leaders,
  promissoryNotes,
  technologies,
} from "@/entities/data/dsCodex";
import { CARD_LORE, type LoreKind } from "./cardLore";
import { DS_CARD_LORE } from "./dsCardLore";
import { lookupCardLore } from "./lookupLore";
import { typeset } from "./typography";

/**
 * Kinds whose DS lore is complete: every DS id of these kinds in the data mirror
 * (`frontend/src/entities/data/dsCodex.ts`) must carry non-empty lore. Later DS
 * lore tickets (T-0680..T-0682) add their kind here as they fill it.
 */
const COMPLETE_KINDS = [
  "ability",
  "breakthrough",
  "technology",
  "promissoryNote",
  "leader",
] as const satisfies readonly LoreKind[];

/** Every DS id the mirror references for a complete kind, faction by faction. */
function referencedDsIds(kind: (typeof COMPLETE_KINDS)[number]): string[] {
  if (kind === "ability") {
    return Object.values(factions).flatMap((faction) => faction.abilities);
  }
  if (kind === "technology") {
    return Object.values(factions).flatMap((faction) => faction.faction_tech);
  }
  if (kind === "promissoryNote") {
    return Object.values(factions).flatMap((faction) => faction.promissory_notes);
  }
  if (kind === "leader") {
    return Object.values(factions).flatMap((faction) => faction.leaders);
  }
  return Object.values(factions).flatMap((faction) =>
    faction.breakthrough ? [faction.breakthrough] : [],
  );
}

const ALL_DS_IDS: Record<(typeof COMPLETE_KINDS)[number], string[]> = {
  ability: Object.keys(abilities),
  breakthrough: Object.keys(breakthroughs),
  technology: Object.keys(technologies),
  promissoryNote: Object.keys(promissoryNotes),
  leader: Object.keys(leaders),
};

describe("dsCardLore", () => {
  it("every referenced DS id of a complete kind has non-empty lore", () => {
    for (const kind of COMPLETE_KINDS) {
      const referenced = referencedDsIds(kind);
      expect(referenced.length).toBeGreaterThan(0);
      // The mirror only carries components DS factions reference.
      expect(new Set(referenced)).toEqual(new Set(ALL_DS_IDS[kind]));
      for (const id of referenced) {
        const text = DS_CARD_LORE[kind][id];
        expect(text, `${kind}:${id}`).toBeTypeOf("string");
        expect(text.trim(), `${kind}:${id}`).not.toBe("");
      }
    }
  });

  it("lookupCardLore resolves every complete DS id to its DS text", () => {
    for (const kind of COMPLETE_KINDS) {
      for (const id of referencedDsIds(kind)) {
        expect(lookupCardLore(kind, id), `${kind}:${id}`).toBe(
          typeset(DS_CARD_LORE[kind][id].trim()),
        );
      }
    }
  });

  it("an official id never resolves to DS lore", () => {
    for (const kind of COMPLETE_KINDS) {
      for (const [id, officialText] of Object.entries(CARD_LORE[kind])) {
        if (!officialText.trim()) continue;
        const resolved = lookupCardLore(kind, id);
        expect(resolved, `${kind}:${id}`).toBe(typeset(officialText.trim()));
        if (id in DS_CARD_LORE[kind]) {
          expect(resolved).not.toBe(typeset(DS_CARD_LORE[kind][id].trim()));
        }
      }
    }
    // No DS component of a complete kind reuses an official id today.
    for (const kind of COMPLETE_KINDS) {
      for (const id of ALL_DS_IDS[kind]) {
        expect(CARD_LORE[kind]).not.toHaveProperty(id);
      }
    }
  });
});
