import { afterEach, describe, expect, it } from "vitest";
import { lookupLoreOr } from "@/entities/lore/lookupLore";
import { getRelicCopyData } from "./relics";
import { setVariantData } from "./variantData";

afterEach(() => setVariantData(null));

describe("getRelicCopyData (T-0245)", () => {
  it("resolves each PAX Shard of the Throne copy to its own name and lore", () => {
    setVariantData({
      variants: ["pax-1.0"],
      badges: {},
      entries: {},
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
    // Copy 1 reads the official card's lore, copy 2 its own.
    expect(lores[0]).toContain("broken piece of the Throne");
    expect(lores[1]).toContain("Elder Qanoj");
  });

  it("falls back to the base card without a copy number or a payload entry", () => {
    setVariantData({
      variants: ["pax-1.0"],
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
