import { afterEach, describe, expect, it } from "vitest";
import { relicPool } from "./cardPoolBrowser";
import { setVariantData } from "@/entities/lookup/variantData";

afterEach(() => setVariantData(null));

describe("relicPool (biblioteka komponentów)", () => {
  it("PAX: trzy kopie Shard of the Throne liczone ze slotów talii", () => {
    // The backend payload keeps every deck slot, including the two repeat_relic copies.
    setVariantData({
      variants: ["pax-1.0"],
      badges: {},
      entries: {},
      decks: { relic: ["codex", "shard", "shard", "shard"] },
    });
    const [group] = relicPool();
    const shard = group.entries.find((entry) => entry.alias === "shard");
    expect(shard?.name).toBe("Shard of the Throne");
    expect(shard?.copies).toBe(3);
    expect(group.entries.find((entry) => entry.alias === "codex")?.copies).toBe(1);
    // The group total counts physical copies, not distinct cards.
    expect(group.entries.reduce((n, entry) => n + (entry.copies ?? 1), 0)).toBe(4);
  });

  it("gra oficjalna: brak talii wariantu, Shard bez mnożnika", () => {
    const [group] = relicPool();
    const shard = group.entries.find((entry) => entry.alias === "shard");
    expect(shard?.copies).toBe(1);
  });
});
