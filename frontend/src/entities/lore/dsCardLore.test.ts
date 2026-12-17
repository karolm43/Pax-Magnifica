import { describe, expect, it } from "vitest";
import {
  abilities,
  attachments as dsAttachments,
  breakthroughs,
  factions,
  leaders,
  promissoryNotes,
  technologies,
  units as dsUnits,
} from "@/entities/data/dsCodex";
import { factionComponents } from "@/domains/setup/factionComponents";
import { CARD_LORE, type LoreKind } from "./cardLore";
import { DS_CARD_LORE } from "./dsCardLore";
import { lookupCardLore, unitLoreId } from "./lookupLore";
import { typeset } from "./typography";

/**
 * Kinds whose DS lore is complete: every DS id of these kinds the Codex can
 * show must carry non-empty lore. `unit` covers the DS unit ids that own a
 * lore slot (upgrades inherit through `unitLoreId`); `feature`/`attachment`
 * cover the ids the DS faction-component chips point at (T-0678).
 */
const COMPLETE_KINDS = [
  "ability",
  "breakthrough",
  "technology",
  "promissoryNote",
  "leader",
  "unit",
  "feature",
  "attachment",
] as const satisfies readonly LoreKind[];

/** Lore ids of the DS faction-component chips of one kind (T-0678 keys). */
function dsChipLoreIds(kind: "feature" | "attachment"): string[] {
  return Object.keys(factions).flatMap((factionId) =>
    factionComponents(factionId)
      .filter((component) => component.source === "ds" && component.lore.kind === kind)
      .map((component) => component.lore.id),
  );
}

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
  if (kind === "unit") {
    // Generic base craft (fighter, cruiser, ...) resolve to official lore;
    // the DS slots are the faction units that live in the DS mirror.
    return Object.values(factions)
      .flatMap((faction) => faction.units)
      .filter((id) => id in dsUnits);
  }
  if (kind === "feature" || kind === "attachment") {
    return dsChipLoreIds(kind);
  }
  return Object.values(factions).flatMap((faction) =>
    faction.breakthrough ? [faction.breakthrough] : [],
  );
}

/** DS unit ids that own a lore slot: every mirror unit without an upgrade base. */
const DS_OWN_UNIT_IDS = Object.keys(dsUnits).filter(
  (id) => !dsUnits[id].upgradesFromUnitId,
);

const ALL_DS_IDS: Record<(typeof COMPLETE_KINDS)[number], string[]> = {
  ability: Object.keys(abilities),
  breakthrough: Object.keys(breakthroughs),
  technology: Object.keys(technologies),
  promissoryNote: Object.keys(promissoryNotes),
  leader: Object.keys(leaders),
  unit: DS_OWN_UNIT_IDS,
  // The mirror also lists chipped-less tokens (glory2, blight, ...); the
  // complete feature set is the chips' lore keys.
  feature: dsChipLoreIds("feature"),
  attachment: Object.keys(dsAttachments),
};

describe("dsCardLore", () => {
  it("every referenced DS id of a complete kind has non-empty lore", () => {
    for (const kind of COMPLETE_KINDS) {
      const referenced = referencedDsIds(kind);
      expect(referenced.length, kind).toBeGreaterThan(0);
      if (kind === "unit") {
        // Referenced DS units are a subset of the own-slot ids: the rest are
        // mirror units no faction lists (Celagrom, Tribune, ...).
        for (const id of referenced) {
          expect(ALL_DS_IDS.unit, `${kind}:${id}`).toContain(id);
        }
      } else {
        // The mirror only carries components DS factions reference.
        expect(new Set(referenced), kind).toEqual(new Set(ALL_DS_IDS[kind]));
      }
      const expected = kind === "unit" ? ALL_DS_IDS.unit : referenced;
      for (const id of expected) {
        const text = DS_CARD_LORE[kind][id];
        expect(text, `${kind}:${id}`).toBeTypeOf("string");
        expect(text.trim(), `${kind}:${id}`).not.toBe("");
      }
    }
  });

  it("lookupCardLore resolves every complete DS id to its DS text", () => {
    for (const kind of COMPLETE_KINDS) {
      const ids = kind === "unit" ? ALL_DS_IDS.unit : referencedDsIds(kind);
      for (const id of ids) {
        expect(lookupCardLore(kind, id), `${kind}:${id}`).toBe(
          typeset(DS_CARD_LORE[kind][id].trim()),
        );
      }
    }
  });

  it("DS unit upgrades inherit the base unit's lore and own no slot", () => {
    const upgrades = Object.values(dsUnits).filter((unit) => unit.upgradesFromUnitId);
    expect(upgrades.length).toBeGreaterThan(0);
    // The DS lore map carries exactly the own-slot ids, no upgrade slots.
    expect(new Set(Object.keys(DS_CARD_LORE.unit))).toEqual(new Set(DS_OWN_UNIT_IDS));
    for (const unit of upgrades) {
      const base = unit.upgradesFromUnitId as string;
      expect(DS_CARD_LORE.unit).not.toHaveProperty(unit.id);
      expect(unitLoreId(unit.id, base), unit.id).toBe(base);
      expect(DS_CARD_LORE.unit[base], unit.id).toBeTypeOf("string");
      expect(lookupCardLore("unit", unitLoreId(unit.id, base)), unit.id).toBe(
        typeset(DS_CARD_LORE.unit[base].trim()),
      );
    }
    // A concrete upgrade keeps its base unit's slot (Trade Port II).
    expect(unitLoreId("celdauri_spacedock2", "celdauri_spacedock")).toBe(
      "celdauri_spacedock",
    );
    expect(lookupCardLore("unit", unitLoreId("celdauri_spacedock2", "celdauri_spacedock"))).toBe(
      lookupCardLore("unit", "celdauri_spacedock"),
    );
    expect(lookupCardLore("unit", "celdauri_spacedock")).not.toBeNull();
    // Own-slot units keep their own id.
    for (const id of DS_OWN_UNIT_IDS) {
      expect(unitLoreId(id, dsUnits[id].upgradesFromUnitId), id).toBe(id);
    }
  });

  it("final coverage: every referenced DS id and DS chip resolves to lore", () => {
    // The DS lore slots are exactly the T-0678 chip keys for these kinds.
    expect(new Set(Object.keys(DS_CARD_LORE.feature))).toEqual(
      new Set(dsChipLoreIds("feature")),
    );
    expect(new Set(Object.keys(DS_CARD_LORE.attachment))).toEqual(
      new Set(dsChipLoreIds("attachment")),
    );
    expect(new Set(dsChipLoreIds("attachment"))).toEqual(new Set(Object.keys(dsAttachments)));
    for (const faction of Object.values(factions)) {
      const byKind: [LoreKind, string[]][] = [
        ["ability", faction.abilities],
        ["technology", faction.faction_tech],
        ["leader", faction.leaders],
        ["promissoryNote", faction.promissory_notes],
        ...(faction.breakthrough ? [["breakthrough" as const, [faction.breakthrough]] as [LoreKind, string[]]] : []),
      ];
      for (const [kind, ids] of byKind) {
        for (const id of ids) {
          const resolved = lookupCardLore(kind, id);
          expect(resolved, `${faction.id}:${kind}:${id}`).not.toBeNull();
          expect(resolved?.trim(), `${faction.id}:${kind}:${id}`).not.toBe("");
        }
      }
      for (const id of faction.units) {
        const resolved = lookupCardLore(
          "unit",
          unitLoreId(id, dsUnits[id]?.upgradesFromUnitId),
        );
        expect(resolved, `${faction.id}:unit:${id}`).not.toBeNull();
        expect(resolved?.trim(), `${faction.id}:unit:${id}`).not.toBe("");
      }
      for (const component of factionComponents(faction.id)) {
        if (component.source !== "ds") continue;
        const resolved = lookupCardLore(component.lore.kind, component.lore.id);
        expect(resolved, `${faction.id}:chip:${component.id}`).not.toBeNull();
        expect(resolved?.trim(), `${faction.id}:chip:${component.id}`).not.toBe("");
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
