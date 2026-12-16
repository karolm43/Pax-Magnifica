/*
 * PAX Support for the Throne tokens and placed relics (T-0212): the owner's panel names the
 * token holders with their count and marks a relic placed next to the board. An official game
 * has neither field, so the whole block stays out of the DOM.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PlayerData } from "@/entities/data/types";
import { setVariantData } from "@/entities/lookup/variantData";
import { PlayerTab } from "./PlayerTab";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";

const seat = (patch: Partial<PlayerData>) =>
  ({
    abilities: [],
    unitsOwned: ["carrier", "fighter", "infantry", "spacedock"],
    unitCounts: {},
    leaders: [],
    leaderIDs: [],
    techs: [],
    exhaustedTechs: [],
    notResearchedFactionTechs: [],
    planets: [],
    exhaustedPlanets: [],
    exhaustedPlanetAbilities: [],
    secretsScored: {},
    knownUnscoredSecrets: {},
    relics: [],
    placedRelics: [],
    fragments: [],
    neighbors: [],
    unfollowedSCs: [],
    scs: [],
    exhaustedSCs: [],
    promissoryNotesInPlayArea: [],
    promissoryTokens: {},
    totalVps: 0,
    tacticalCC: 3, fleetCC: 3, strategicCC: 2, ccReinf: 8,
    tg: 0, commodities: 0, commoditiesTotal: 4,
    soCount: 0, acCount: 0, pnCount: 0,
    resources: 0, totResources: 0, influence: 0, totInfluence: 0,
    optimalResources: 0, totOptimalResources: 0, optimalInfluence: 0, totOptimalInfluence: 0,
    flexValue: 0, totFlexValue: 0,
    spaceArmyRes: 0, groundArmyRes: 0, spaceArmyHealth: 0, groundArmyHealth: 0,
    spaceArmyCombat: 0, groundArmyCombat: 0,
    ...patch,
  }) as unknown as PlayerData;

const SOL = seat({
  discordId: "p1",
  color: "red",
  faction: "sol",
  displayName: "The Federation of Sol",
});

const NEKRO = seat({
  discordId: "p2",
  color: "blue",
  faction: "nekro",
  displayName: "The Nekro Virus",
});

const paxPlayer = seat({
  ...SOL,
  promissoryNotesInPlayArea: ["red_sftt"],
  promissoryTokens: { red_sftt: ["p1", "p1"] },
  placedRelics: ["absol_luxarchtreatise"],
});

const GAME = {
  playerData: [paxPlayer, NEKRO],
  factionColorMap: { red: { faction: "sol" }, blue: { faction: "nekro" } },
  tiles: {},
  objectives: { stage1Objectives: [], stage2Objectives: [], customObjectives: [], allObjectives: [] },
  vpsToWin: 10,
  gameRound: 2,
};

const OFFICIAL_GAME = { ...GAME, playerData: [SOL, NEKRO] };

const state = vi.hoisted(() => ({ game: null as typeof GAME | null }));

vi.mock("@/state/useGameContext", () => ({
  useGameContext: () => state.game,
  useGameData: () => state.game,
  useDecalOverrides: () => ({ decalOverrides: {} }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { phase: "action", activeTurnPlayer: "red" } }),
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => state.game?.playerData[0] ?? null,
}));
vi.mock("@/api/usePlayerData", () => ({ usePlayerData: () => ({ data: undefined }) }));
vi.mock("@/domains/game-shell/components/SecretHand/usePlayerHand", () => ({
  usePlayerHand: () => ({
    data: { actionCards: [], secretObjectives: [], promissoryNotes: [] },
    isLoading: false,
  }),
}));
vi.mock("@/api/useBoardEditor", async (original) => ({
  ...(await original<typeof import("@/api/useBoardEditor")>()),
  useActivityFeed: () => ({ data: { players: {} } }),
}));
vi.mock("@/domains/chat/FactionVoice", () => ({ FactionVoice: () => null }));

const show = (game: typeof GAME) => {
  state.game = game;
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <PlayerTab />
      </MemoryRouter>
    </QueryClientProvider>,
  );
};

afterEach(() => {
  state.game = null;
  setVariantData(null);
});

describe("PlayerTab - PAX tokens and placed relics", () => {
  it("names the token holders with their count and marks a relic placed next to the board", () => {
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
    show(GAME);

    const pax = screen.getByRole("group", { name: "PAX holdings" });
    expect(within(pax).getByRole("button", { name: /Support for the Throne/ })).toBeTruthy();
    expect(
      within(pax).getByRole("listitem", { name: "The Federation of Sol: 2 control tokens" }),
    ).toBeTruthy();
    expect(within(pax).getByRole("button", { name: /Luxarch Treatise/ })).toBeTruthy();
    expect(within(pax).getByText("placed next to the board")).toBeTruthy();
  });

  it("renders nothing in an official game", () => {
    show(OFFICIAL_GAME);

    expect(screen.queryByRole("group", { name: "PAX holdings" })).toBeNull();
    expect(screen.queryByText("placed next to the board")).toBeNull();
  });
});
