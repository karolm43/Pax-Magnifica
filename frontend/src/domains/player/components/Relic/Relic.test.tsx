/*
 * Physical copies of a repeated relic (T-0245): the PAX Shard of the Throne chip and its
 * detail card show the copy's own name and lore, resolved from `/variant-data.relic_copies`.
 */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { setVariantData } from "@/entities/lookup/variantData";
import { Relic } from "./Relic";
import { RelicCard } from "./RelicCard";

const PAX_SHARDS = {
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
};

afterEach(() => {
  cleanup();
  setVariantData(null);
});

describe("Relic copy identity (T-0245)", () => {
  it("names the chip after the physical copy", () => {
    setVariantData(PAX_SHARDS);
    render(<Relic relicId="shard" copyNumber={2} />);
    expect(screen.getByRole("button", { name: "Shard of the Throne (2)" })).toBeTruthy();
  });

  it("shows the copy's own lore in the detail card", () => {
    setVariantData(PAX_SHARDS);
    render(<RelicCard relicId="shard" copyNumber={1} />);
    expect(screen.getByText("Shard of the Throne (1)")).toBeTruthy();
    expect(screen.getByText(/broken piece of the Throne/)).toBeTruthy();
  });

  it("keeps the plain card without a copy number", () => {
    setVariantData(PAX_SHARDS);
    render(<Relic relicId="shard" />);
    expect(screen.getByRole("button", { name: "Shard of the Throne" })).toBeTruthy();
  });
});
