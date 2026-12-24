import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import type { GameData } from "@/entities/game/types";
import { useTechTableStore } from "@/domains/technology/techTableStore";
import { GameDataContext } from "@/state/GameContextProvider";
import { BoardSearch } from "./BoardSearch";
import { useDeckSearchStore } from "./deckSearchStore";

const seat = (faction: string, techs: string[]) => ({
  faction, color: "red", scs: [], techs, exhaustedTechs: [], factionTechs: [], notResearchedFactionTechs: [], relics: [], leaders: [],
  planets: [], promissoryNotesInPlayArea: [], secretsScored: {}, knownUnscoredSecrets: {}, fragments: [],
});
const game = {
  playerData: [seat("sol", ["amd"]), seat("hacan", ["amd"])],
  tiles: {}, factionColorMap: {}, lawsInPlay: [], objectives: { allObjectives: [] }, planetIdToPlanetTile: {}, strategyCards: [],
  cardPool: {
    actionCardDeck: [], actionCardDiscard: ["sabo1"], culturalExploreDeck: [], culturalExploreDiscard: [], industrialExploreDeck: [],
    industrialExploreDiscard: [], hazardousExploreDeck: [], hazardousExploreDiscard: [], frontierExploreDeck: [], frontierExploreDiscard: [],
    purgedCards: [],
  },
} as unknown as GameData;

function search(text: string) {
  render(<GameDataContext.Provider value={game}><BoardSearch /></GameDataContext.Provider>);
  const field = screen.getByRole("combobox");
  fireEvent.change(field, { target: { value: text } });
  const options = screen.getAllByRole("option").map((o) => o.textContent);
  fireEvent.keyDown(field, { key: "Enter" });
  return options;
}

beforeEach(() => {
  useTechTableStore.setState({ open: false, selected: null, hosts: 0 });
  useDeckSearchStore.setState({ request: null });
});

describe("BoardSearch leads to what it found (T-0880)", () => {
  it("opens the technologies on one that nobody has", () => {
    expect(search("Assault Cannon")[0]).toBe("TechAssault CannonNobody has it");
    expect(useTechTableStore.getState()).toMatchObject({ open: true, selected: "asc" });
    expect(useDeckSearchStore.getState().request).toBeNull();
  });

  it("finds a technology several players have once, with its owners", () => {
    const found = search("Antimass Deflectors").filter((o) => o?.startsWith("Tech"));
    expect(found).toHaveLength(1);
    expect(found[0]).toMatch(/sol, hacan$/i);
    expect(useTechTableStore.getState()).toMatchObject({ open: true, selected: "amd" });
  });

  it("a discarded card still opens its deck on the discard pile, not the technologies", () => {
    search("Sabotage");
    expect(useDeckSearchStore.getState().request).toMatchObject({ deckId: "action", tab: "discard" });
    expect(useTechTableStore.getState().open).toBe(false);
  });
});
