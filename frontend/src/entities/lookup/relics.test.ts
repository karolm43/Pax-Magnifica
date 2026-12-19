import { afterEach, describe, expect, it } from "vitest";
import { lookupLoreOr } from "@/entities/lore/lookupLore";
import { getRelicCopyData } from "./relics";
import { setVariantData } from "./variantData";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

afterEach(() => setVariantData(null));

describe("getRelicCopyData (T-0245)", () => {
  it("resolves each PAX Shard of the Throne copy to its own name and lore", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      // The Absol shard copies are not in the (official-only) frontend mirrors;
      // in a PAX game their entries arrive with `/variant-data`, as here (T-0405).
      entries: {
        relics: {
          absol_shardofthethrone1: {
            alias: "absol_shardofthethrone1",
            name: "Shard of the Throne (1)",
            text: "x",
            source: "absol",
            // Asset flavour text of the copy (its lore reads through the shard alias).
            flavourText:
              '*"What power does a broken piece of the Throne of Emperors hold? To me, none. But to everyone else..."*',
          },
          absol_shardofthethrone2: {
            alias: "absol_shardofthethrone2",
            name: "Shard of the Throne (2)",
            text: "x",
            source: "absol",
          },
          absol_shardofthethrone3: {
            alias: "absol_shardofthethrone3",
            name: "Shard of the Throne (3)",
            text: "x",
            source: "absol",
          },
        },
      },
      decks: { relic: ["codex", "shard", "shard", "shard"] },
      relic_copies: {
        shard: [
          "absol_shardofthethrone1",
          "absol_shardofthethrone2",
          "absol_shardofthethrone3",
        ],
      },
    });

    const names = [1, 2, 3].map((copy) => getRelicCopyData("shard", copy)?.name);
    expect(names).toEqual([
      "Shard of the Throne (1)",
      "Shard of the Throne (2)",
      "Shard of the Throne (3)",
    ]);

    const lores = [1, 2, 3].map((copy) => {
      const data = getRelicCopyData("shard", copy);
      return lookupLoreOr("relic", data?.alias, data?.flavourText);
    });
    expect(new Set(lores).size).toBe(3);
    expect(lores.every((text) => Boolean(text))).toBe(true);
    // Each copy reads its own lore slot: copy 1 through the shard alias (base entry),
    // copies 2 and 3 their own entries — compared to the lore module, not pinned prose.
    expect(lores).toEqual([
      lookupLoreOr("relic", "shard"),
      lookupLoreOr("relic", "absol_shardofthethrone2"),
      lookupLoreOr("relic", "absol_shardofthethrone3"),
    ]);
  });

  it("falls back to the base card without a copy number or a payload entry", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: {},
      decks: { relic: ["codex", "shard"] },
    });
    expect(getRelicCopyData("shard")?.name).toBe("Shard of the Throne");
    // The payload knows no copy 7: the game's single id is shown instead of nothing.
    expect(getRelicCopyData("shard", 7)?.name).toBe("Shard of the Throne");
  });

  it("keeps a relic without copies unchanged", () => {
    expect(getRelicCopyData("codex", 2)?.name).toBe("The Codex");
  });
});
