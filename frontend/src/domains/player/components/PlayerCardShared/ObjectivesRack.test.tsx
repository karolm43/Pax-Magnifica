/*
 * ObjectivesRack pairs a repeated relic with its own copy number (T-0245): the n-th
 * occurrence of `shard` in the hand is the n-th number, so two Shard chips show two different
 * names and the rack never reuses one copy's identity for the other.
 */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { setVariantData } from "@/entities/lookup/variantData";
import { ObjectivesRack } from "./ObjectivesRack";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

const PAX_SHARDS = {
  variants: [PAX_CONTENT_SET],
  badges: {},
  // The Absol shard copies are not in the (official-only) frontend mirrors; in a PAX
  // game their entries arrive with `/variant-data`, as here (T-0405).
  entries: {
    relics: {
      absol_shardofthethrone1: {
        alias: "absol_shardofthethrone1",
        name: "Shard of the Throne (1)",
        text: "x",
        source: "absol",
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
};

afterEach(() => {
  cleanup();
  setVariantData(null);
});

describe("ObjectivesRack - relic copy pairing (T-0245)", () => {
  it("gives the n-th relic occurrence the n-th copy number", () => {
    setVariantData(PAX_SHARDS);
    render(
      <ObjectivesRack
        secretsScored={{}}
        promissoryNotes={[]}
        relics={["shard", "codex", "shard"]}
        relicCopies={{ shard: [2, 3] }}
      />,
    );
    expect(screen.getByRole("button", { name: "Shard of the Throne (2)" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Shard of the Throne (3)" })).toBeTruthy();
    // A relic without numbers is untouched.
    expect(screen.getByRole("button", { name: "The Codex" })).toBeTruthy();
  });

  it("shows the plain card when the game carries no copy numbers", () => {
    setVariantData(PAX_SHARDS);
    render(
      <ObjectivesRack
        secretsScored={{}}
        promissoryNotes={[]}
        relics={["shard", "shard"]}
      />,
    );
    expect(screen.getAllByRole("button", { name: "Shard of the Throne" })).toHaveLength(2);
  });
});
