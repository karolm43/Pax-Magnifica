import { describe, expect, it } from "vitest";
import { OFFICIAL_SOURCES } from "@/entities/data/officialSources";
import { planets } from "@/entities/data/planets";
import {
  factionComponentFactionIds,
  factionComponents,
} from "@/domains/setup/factionComponents";
import { CARD_LORE, LORE_ALIASES } from "./cardLore";
import { lookupCardLore, unitLoreId } from "./lookupLore";

describe("lookupCardLore", () => {
  it("puste pole i nieznana karta = null (UI nic nie pokazuje)", () => {
    expect(lookupCardLore("leader", "nie-ma-takiej-karty")).toBeNull();
    expect(lookupCardLore("agenda", null)).toBeNull();
    const [emptyId] = Object.entries(CARD_LORE.agenda).find(([, text]) => !text.trim()) ?? [];
    if (emptyId) expect(lookupCardLore("agenda", emptyId)).toBeNull();
  });

  it("agenda Absol o tej samej nazwie czyta lore oficjalnej karty (alias)", () => {
    const aliases = LORE_ALIASES.agenda ?? {};
    expect(aliases["absol_mutiny"]).toBe("mutiny");
    expect(aliases["absol_leak"]).toBe("classified");
    for (const [absolId, officialId] of Object.entries(aliases)) {
      expect(CARD_LORE.agenda).toHaveProperty(officialId);
      expect(lookupCardLore("agenda", absolId)).toBe(lookupCardLore("agenda", officialId));
    }
    // nowe karty Absol mają własne pola
    expect(CARD_LORE.agenda).toHaveProperty("absol_pax");
    for (const n of [1, 2, 3, 4]) expect(CARD_LORE.agenda).toHaveProperty(`absol_emergency${n}`);
  });

  it("attach exploration card with an empty slot reads its attachment's lore", () => {
    expect(CARD_LORE.exploration.ds).toBe("");
    expect(lookupCardLore("exploration", "ds")).toBe(lookupCardLore("attachment", "dysonsphere"));
    expect(lookupCardLore("exploration", "ds")).not.toBeNull();
  });

  it("every relic fragment and generic unit has a slot to write into", () => {
    for (const id of ["crf1", "hrf1", "irf1", "urf1"]) expect(CARD_LORE.exploration).toHaveProperty(id);
    for (const id of ["fighter", "cruiser", "spacedock"]) expect(CARD_LORE.unit).toHaveProperty(id);
  });

  it("Corsair keeps its own slot; other upgrades read the base unit's", () => {
    expect(unitLoreId("mentak_cruiser3", "cruiser2")).toBe("mentak_cruiser3");
    expect(unitLoreId("cruiser2", "cruiser")).toBe("cruiser");
    for (const id of ["mentak_cruiser3", "naaz_voltron"]) {
      expect(CARD_LORE.unit).toHaveProperty(id);
    }
    for (const [id, target] of Object.entries(LORE_ALIASES.unit ?? {})) {
      expect(CARD_LORE.unit).toHaveProperty(target);
      expect(lookupCardLore("unit", id)).toBe(lookupCardLore("unit", target));
    }
    for (const id of ["cavalry1", "cavalry2"]) {
      expect(lookupCardLore("unit", unitLoreId(id))).toBe(lookupCardLore("promissoryNote", "cavalry"));
      expect(lookupCardLore("unit", unitLoreId(id))).not.toBeNull();
    }
  });

  it("karty usunięte przez PoK/Codex/TE nie mają pól", () => {
    for (const gone of ["core_mining", "rt_biotic", "crown_of_thalnos", "representative_government"]) {
      expect(CARD_LORE.agenda).not.toHaveProperty(gone);
    }
    for (const gone of ["md_base", "md_c1", "x89_base", "x89", "iihq"]) {
      expect(CARD_LORE.technology).not.toHaveProperty(gone);
    }
    expect(CARD_LORE.leader).not.toHaveProperty("xxchahero");
    expect(CARD_LORE.leader).toHaveProperty("xxchahero-te");
  });

  it("every official faction component resolves to non-empty lore (T-0678)", () => {
    // DS components carry `source: "ds"` and get their own guard with their lore
    // texts (T-0682); the official guard skips them here.
    for (const factionId of factionComponentFactionIds()) {
      for (const blackSpectrumPlots of [false, true]) {
        for (const component of factionComponents(factionId, blackSpectrumPlots)) {
          if (component.source === "ds") continue;
          expect(
            lookupCardLore(component.lore.kind, component.lore.id),
            `${factionId}:${component.id}`,
          ).not.toBeNull();
        }
      }
    }
  });

  it("every official planet has non-empty planet lore (T-0678)", () => {
    const officialIds = new Set(
      planets.filter((planet) => OFFICIAL_SOURCES.has(planet.source)).map((planet) => planet.id),
    );
    expect(officialIds.size).toBeGreaterThan(0);
    for (const id of officialIds) {
      expect(lookupCardLore("planet", id), id).not.toBeNull();
    }
  });

  it("szablon obejmuje aktywne karty każdego rodzaju", () => {
    for (const kind of Object.keys(CARD_LORE) as (keyof typeof CARD_LORE)[]) {
      expect(Object.keys(CARD_LORE[kind]).length).toBeGreaterThan(0);
    }
  });

  it("karty PAX (relikty i jednostki Absol, Alliance i talie BSP) mają lore i aliasy", () => {
    for (const id of [
      "absol_luxarchtreatise",
      "absol_plenaryorbital",
      "absol_syncretone",
      "absol_tyrantslament",
    ]) {
      expect(lookupCardLore("relic", id)).not.toBeNull();
    }
    for (const id of ["plenaryorbital", "tyrantslament"]) {
      expect(lookupCardLore("unit", id)).not.toBeNull();
    }
    for (const faction of [
      "arborec", "argent", "ghost", "l1z1x", "letnev",
      "mentak", "muaat", "sol", "winnu", "xxcha",
    ]) {
      expect(lookupCardLore("promissoryNote", `bsp_${faction}_alliance`)).not.toBeNull();
    }
    for (const kind of ["relic", "actionCard", "exploration"] as const) {
      for (const [paxId, officialId] of Object.entries(LORE_ALIASES[kind] ?? {})) {
        expect(CARD_LORE[kind]).toHaveProperty(officialId);
        expect(lookupCardLore(kind, paxId)).toBe(lookupCardLore(kind, officialId));
      }
    }
    expect(lookupCardLore("exploration", "bsp_demilitarized_zone")).toBe(
      lookupCardLore("exploration", "dmz"),
    );
  });
});
