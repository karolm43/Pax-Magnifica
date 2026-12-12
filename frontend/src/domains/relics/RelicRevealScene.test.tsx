/*
 * The reveal scene shows the exact Shard of the Throne copy that was drawn (T-0245): the
 * backend puts the copy number in `relicReveal.copy`, the scene resolves that copy's own
 * name and lore.
 */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { setVariantData } from "@/entities/lookup/variantData";
import { RelicRevealScene } from "./RelicRevealScene";

afterEach(() => {
  cleanup();
  setVariantData(null);
});

describe("RelicRevealScene - relic copies (T-0245)", () => {
  it("names and explains the physical copy from the reveal", () => {
    setVariantData({
      variants: ["pax-1.0"],
      badges: {},
      // The Absol shard copies are not in the (official-only) frontend mirrors; in a
      // PAX game their entries arrive with `/variant-data`, as here (T-0405).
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
    });
    render(
      <RelicRevealScene
        reveal={{ seq: 1, playerId: "p1", relicId: "shard", source: "deck", copy: 3 }}
        who="Sol Table"
        rgb="255 0 0"
        names={{}}
        onClose={() => {}}
      />,
    );
    expect(
      screen.getByRole("dialog", { name: "Relic revealed: Shard of the Throne (3)" }),
    ).toBeTruthy();
    expect(screen.getByText(/Old Winnaran chronicles/)).toBeTruthy();
  });
});
