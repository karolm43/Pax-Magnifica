/* T-0610: every key in DS_FACTION_LORE is a Discordant Stars faction id from
 * assets/data/factions/ds.json (read from the asset in the test — no
 * hardcoded id list copied into the frontend). */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { DS_FACTION_LORE } from "./dsFactionLore";

interface DsFactionEntry {
  alias: string;
  factionName: string;
}

const DS_FACTIONS = JSON.parse(
  readFileSync(resolve(__dirname, "../../../../assets/data/factions/ds.json"), "utf-8"),
) as DsFactionEntry[];

describe("DS_FACTION_LORE", () => {
  it("keys are Discordant Stars ids from ds.json", () => {
    const dsIds = new Set(DS_FACTIONS.map((faction) => faction.alias));
    expect(dsIds.size).toBeGreaterThan(0); // anti-vacuity: the asset parsed
    const keys = Object.keys(DS_FACTION_LORE);
    expect(keys.length).toBeGreaterThan(0); // anti-vacuity: entries exist
    for (const key of keys) {
      expect(dsIds.has(key), `${key} is not a Discordant Stars id in ds.json`).toBe(true);
    }
  });

  it("lists every Discordant Stars faction from ds.json, alphabetical", () => {
    const aliases = DS_FACTIONS.map((faction) => faction.alias).sort();
    expect(Object.keys(DS_FACTION_LORE)).toEqual(aliases);
  });

  it("gives every DS faction a quote, author, and non-empty lore, with Bentor paywall blocks", () => {
    for (const [id, entry] of Object.entries(DS_FACTION_LORE)) {
      expect(entry.quote?.trim().length, `${id} quote`).toBeGreaterThan(0);
      expect(entry.quoteAuthor?.trim().length, `${id} quoteAuthor`).toBeGreaterThan(0);
      expect(Array.isArray(entry.lore) && entry.lore.length > 0, `${id} lore`).toBe(true);
    }

    const bentor = DS_FACTION_LORE.bentor;
    expect(bentor.paywallNotice).toContain("subscribe to unlock");
    const blocks = Array.isArray(bentor.lore) ? bentor.lore : [];
    const previewCount = blocks.filter((b) => !b.redacted).length;
    const redactedCount = blocks.filter((b) => b.redacted).length;
    expect(previewCount).toBe(3);
    expect(redactedCount).toBeGreaterThanOrEqual(4);
  });
});
