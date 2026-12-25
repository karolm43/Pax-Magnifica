/*
 * PAX holdings look (T-0217): the block is headed by the PAX seal, each placed relic keeps the
 * rack's relic chip, and every Support for the Throne holder is its own list item - a player tag
 * plus a count - whose accessible name still says "<name>: N control token(s)".
 */
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PlayerData } from "@/entities/data/types";
import { setVariantData } from "@/entities/lookup/variantData";
import { PaxHoldings } from "./PaxHoldings";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

vi.mock("@/domains/player/components/PromiseCard/PromiseCard", () => ({ PromiseCards: () => null }));

const seat = (patch: Partial<PlayerData>) =>
  ({
    relics: [],
    placedRelics: [],
    promissoryNotesInPlayArea: [],
    promissoryTokens: {},
    ...patch,
  }) as unknown as PlayerData;

const SOL = seat({ discordId: "p1", color: "red", faction: "sol", displayName: "Sol Table" });
const HACAN = seat({ discordId: "p2", color: "yellow", faction: "hacan", displayName: "Hacan Table" });

afterEach(() => {
  cleanup();
  setVariantData(null);
});

describe("PaxHoldings - look", () => {
  it("heads the block with the PAX seal and lists each token holder with a count", () => {
    // The Absol Luxarch Treatise is not in the (official-only) frontend mirrors; in a
    // PAX game its entry arrives with `/variant-data`, as here (T-0405).
    setVariantData({
      variants: [PAX_CONTENT_SET],
      badges: {},
      entries: {
        relics: {
          absol_luxarchtreatise: {
            alias: "absol_luxarchtreatise",
            name: "Luxarch Treatise",
            text: "x",
            source: "absol",
          },
        },
      },
      decks: {},
    });
    const owner = seat({
      ...SOL,
      placedRelics: ["absol_luxarchtreatise"],
      promissoryNotesInPlayArea: ["red_sftt"],
      promissoryTokens: { red_sftt: ["p1", "p2", "p1"] },
    });
    render(<PaxHoldings player={owner} players={[owner, HACAN]} />);

    const block = screen.getByRole("group", { name: "PAX holdings" });
    expect(within(block).getByRole("img", { name: "PAX component" })).toBeTruthy();

    const relics = within(block).getByRole("group", { name: "Placed relics" });
    expect(within(relics).getByRole("button", { name: /Luxarch Treatise/ })).toBeTruthy();

    const tokens = within(block).getByRole("group", {
      name: "Support for the Throne control tokens",
    });
    const holders = within(tokens).getByRole("list", { name: "Token holders" });
    const items = within(holders).getAllByRole("listitem");
    expect(items.map((li) => li.getAttribute("aria-label"))).toEqual([
      "Sol Table: 2 control tokens",
      "Hacan Table: 1 control token",
    ]);
    expect(within(items[0]).getByText("Sol Table")).toBeTruthy();
    expect(within(items[0]).getByText("×2")).toBeTruthy();
  });

  it("hides a token row whose note is no longer in play", () => {
    const owner = seat({ ...SOL, promissoryTokens: { red_sftt: ["p2"] } });
    render(<PaxHoldings player={owner} players={[owner, HACAN]} />);

    expect(screen.queryByRole("group", { name: "PAX holdings" })).toBeNull();
  });
});
