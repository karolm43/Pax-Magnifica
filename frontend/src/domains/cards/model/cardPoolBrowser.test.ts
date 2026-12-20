import { afterEach, describe, expect, it } from "vitest";
import { explorationPool, relicPool } from "./cardPoolBrowser";
import { setVariantData } from "@/entities/lookup/variantData";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { lookupLoreOr } from "@/entities/lore/lookupLore";

afterEach(() => setVariantData(null));

// The Absol shard copies are not in the (official-only) frontend mirrors; in a PAX
// game their entries arrive with `/variant-data`, as here (T-0405).
const SHARD_COPY_ENTRIES = {
  absol_shardofthethrone1: {
    alias: "absol_shardofthethrone1",
    name: "Shard of the Throne (1)",
    text: "x",
    source: "absol",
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
};

describe("relicPool (biblioteka komponentów)", () => {
  it("PAX: każda kopia Shard of the Throne to osobny kafelek z własnym lore", () => {
    // The game deck keeps one `shard` id repeated; `relic_copies` maps the slots to the
    // physical copies so the library can show each one with its own name and lore.
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: { relics: SHARD_COPY_ENTRIES },
      decks: { relic: ["codex", "shard", "shard", "shard"] },
      relic_copies: {
        shard: [
          "absol_shardofthethrone1",
          "absol_shardofthethrone2",
          "absol_shardofthethrone3",
        ],
      },
    });
    const [group] = relicPool();
    const shards = group.entries.filter((entry) =>
      entry.alias.startsWith("absol_shardofthethrone"),
    );
    expect(shards.map((entry) => entry.alias)).toEqual([
      "absol_shardofthethrone1",
      "absol_shardofthethrone2",
      "absol_shardofthethrone3",
    ]);
    expect(shards.map((entry) => entry.name)).toEqual([
      "Shard of the Throne (1)",
      "Shard of the Throne (2)",
      "Shard of the Throne (3)",
    ]);
    // Each copy is one physical card (no ×N), and every copy has its own lore text.
    expect(shards.map((entry) => entry.copies)).toEqual([1, 1, 1]);
    const lores = new Set(shards.map((entry) => entry.flavor));
    expect(lores.size).toBe(3);
    expect([...lores].every((text) => !!text)).toBe(true);
    // The collapsed official id is no longer a tile of its own.
    expect(group.entries.find((entry) => entry.alias === "shard")).toBeUndefined();
    // The group total counts physical copies, not distinct cards.
    expect(group.entries.reduce((n, entry) => n + (entry.copies ?? 1), 0)).toBe(4);
  });

  it("PAX z jedną kopią: jeden kafelek Shard of the Throne (1) z własnym lore", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: { relics: SHARD_COPY_ENTRIES },
      decks: { relic: ["codex", "shard"] },
      relic_copies: { shard: ["absol_shardofthethrone1"] },
    });
    const [group] = relicPool();
    const shard = group.entries.find(
      (entry) => entry.alias === "absol_shardofthethrone1",
    );
    expect(shard?.name).toBe("Shard of the Throne (1)");
    expect(shard?.copies).toBe(1);
    expect(shard?.flavor).toBeTruthy();
    // The collapsed official id is not a second tile.
    expect(group.entries.find((entry) => entry.alias === "shard")).toBeUndefined();
    // Physical copies, not distinct cards: Codex + the one Shard.
    expect(group.entries.reduce((n, entry) => n + (entry.copies ?? 1), 0)).toBe(2);
  });

  it("relikwia bez osobnych kopii zachowuje mnożnik ×N", () => {
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: {},
      decks: { relic: ["codex", "codex"] },
    });
    const [group] = relicPool();
    const codex = group.entries.find((entry) => entry.alias === "codex");
    expect(codex?.copies).toBe(2);
    expect(codex?.name).toBe("The Codex");
  });

  it("gra oficjalna: brak talii wariantu, Shard bez mnożnika", () => {
    const [group] = relicPool();
    const shard = group.entries.find((entry) => entry.alias === "shard");
    expect(shard?.copies).toBe(1);
  });
});

describe("explorationPool - lore kopii na kafelku Codex", () => {
  it("Enigmatic Device: copies 2 i oba teksty ed1 + ed2 w kolejności talii", () => {
    const [group] = explorationPool("Frontier");
    const entry = group.entries.find((item) => item.name === "Enigmatic Device");
    const ed1 = lookupLoreOr("exploration", "ed1");
    const ed2 = lookupLoreOr("exploration", "ed2");
    expect(ed1).toBeTruthy();
    expect(ed2).toBeTruthy();
    expect(ed1).not.toBe(ed2);
    expect(entry?.copies).toBe(2);
    expect(entry?.flavor).toBe(`${ed1}\n\n${ed2}`);
  });

  it("kopia z tym samym lore nie powtarza tekstu", () => {
    const shared = "*One shared story.*";
    setVariantData({
      variants: [],
      badges: {},
      entries: {
        explores: {
          dup1: {
            id: "dup1",
            type: "Frontier",
            name: "Test Card",
            text: "Gain 1 trade good.",
            source: "pok",
            flavorText: shared,
          },
          dup2: {
            id: "dup2",
            type: "Frontier",
            name: "Test Card",
            text: "Gain 1 trade good.",
            source: "pok",
            flavorText: shared,
          },
        },
      },
      decks: { explore: ["dup1", "dup2"] },
    });
    const [group] = explorationPool("Frontier");
    expect(group.entries).toHaveLength(1);
    const tile = group.entries[0];
    expect(tile.copies).toBe(2);
    expect(tile.flavor).toBe(lookupLoreOr("exploration", "dup1", shared));
    expect(tile.flavor).not.toContain("\n\n");
  });
});
