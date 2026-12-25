import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { PlayerData } from "@/entities/data/types";
import { useSettingsStore } from "@/state/appStore";
import { PlayerTab } from "./PlayerTab";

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
    fragments: [],
    neighbors: [],
    unfollowedSCs: [],
    scs: [],
    exhaustedSCs: [],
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
  techs: ["nm", "amd", "cv2"],
  exhaustedTechs: ["amd"],
  scs: [1],
  soCount: 1,
  // The server lets the owner see it; it belongs to the hand, not to the cards in play.
  knownUnscoredSecrets: { uf: 1 },
});

const NEKRO = seat({
  discordId: "p2",
  color: "blue",
  faction: "nekro",
  displayName: "The Nekro Virus",
  totalVps: 3,
  acCount: 4,
  soCount: 2,
  pnCount: 5,
});

const GAME = {
  playerData: [SOL, NEKRO],
  tiles: {},
  objectives: { stage1Objectives: [], stage2Objectives: [], customObjectives: [], allObjectives: [] },
  vpsToWin: 10,
  gameRound: 2,
};

vi.mock("@/state/useGameContext", () => ({
  useGameContext: () => undefined,
  useGameData: () => GAME,
  useDecalOverrides: () => ({ decalOverrides: {} }),
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { phase: "action", activeTurnPlayer: "red" } }),
}));
vi.mock("@/domains/game-shell/components/TurnControls/useDeskPlayer", () => ({
  useDeskPlayer: () => GAME.playerData.find((p) => p.discordId === SOL.discordId),
}));
vi.mock("@/api/usePlayerData", () => ({ usePlayerData: () => ({ data: undefined }) }));
const usePlayerHand = vi.fn((_gameId: string, _options: unknown) => ({
  data: { actionCards: ["sabo1"], secretObjectives: ["uf"], promissoryNotes: [] },
  isLoading: false,
}));
vi.mock("@/domains/game-shell/components/SecretHand/usePlayerHand", () => ({
  usePlayerHand: (gameId: string, options: unknown) => usePlayerHand(gameId, options),
}));
vi.mock("@/api/useBoardEditor", async (original) => ({
  ...(await original<typeof import("@/api/useBoardEditor")>()),
  useActivityFeed: () => ({
    data: { players: { p1: { display_name: "Anna" }, p2: { display_name: "Bartek" } } },
  }),
}));
vi.mock("@/domains/chat/FactionVoice", () => ({ FactionVoice: () => null }));

const page = () => (
  <QueryClientProvider client={new QueryClient()}>
    <MemoryRouter>
      <PlayerTab />
    </MemoryRouter>
  </QueryClientProvider>
);
const show = () => render(page());

/** True when `a` comes before `b` in the document. */
const before = (a: HTMLElement, b: HTMLElement) =>
  Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);

describe("PlayerTab: the boards are ready before they are looked at", () => {
  // Factions no other test here shows, so nothing is loaded by accident.
  const HACAN = seat({ discordId: "p3", color: "green", faction: "hacan", displayName: "Hacan" });
  const LOST = seat({ discordId: "p4", color: "black", faction: "test_lost", displayName: "Lost" });
  const asked: string[] = [];
  /** Every picture has answered (they answer in microtasks). */
  const settled = () => act(() => new Promise((resolve) => setTimeout(resolve)));

  beforeEach(() => {
    asked.length = 0;
    GAME.playerData = [SOL, HACAN, LOST];
    vi.stubGlobal(
      "Image",
      class {
        naturalWidth = 600;
        naturalHeight = 800;
        onload?: () => void;
        onerror?: () => void;
        set src(url: string) {
          asked.push(url);
          queueMicrotask(() => (url.includes("test_lost") ? this.onerror?.() : this.onload?.()));
        }
      },
    );
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  });

  afterEach(() => {
    GAME.playerData = [SOL, NEKRO];
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("asks for every seat's portrait when it opens and shows it on the first render after a change", async () => {
    show();
    await settled();
    expect(asked).toEqual(
      expect.arrayContaining(["/faction_portraits/sol.png", "/faction_portraits/hacan.png"]),
    );
    // Synchronous on purpose: nothing may load between the click and the look.
    fireEvent.click(screen.getByRole("button", { name: "Show Hacan" }));
    const sheet = within(screen.getByRole("region", { name: /Hacan.*faction sheet$/ }));
    const pictures = sheet
      .getAllByRole("presentation", { hidden: true })
      .map((img) => img.getAttribute("src"));
    expect(pictures).toContain("/faction_portraits/hacan.png");
  });

  it("does not ask for a missing portrait again on fresh game data", async () => {
    const { rerender } = show();
    await settled();
    const once = asked.length;
    GAME.playerData = [...GAME.playerData];
    rerender(page());
    await settled();
    expect(asked).toHaveLength(once);
  });
});

describe("PlayerTab", () => {
  beforeEach(() => usePlayerHand.mockClear());

  it("lays the sheet and then the table pieces on one mat, with the advisor after it", () => {
    show();
    const mat = screen.getByRole("region", { name: "The Federation of Sol: play area" });
    const sheet = within(mat).getByRole("region", { name: /faction sheet$/ });
    const table = within(mat).getByRole("group", { name: "On the table" });
    const advisor = screen.getByRole("region", { name: "Advisor" });
    expect(before(sheet, table)).toBe(true);
    expect(before(table, advisor)).toBe(true);
    expect(mat).not.toContainElement(advisor);

    for (const name of ["Technologies", "Strategy cards", "Planets", "Cards in play", "Hand cards"]) {
      expect(within(table).getByRole("region", { name })).toBeInTheDocument();
    }
    const briefing = within(advisor).getByRole("region", { name: "Briefing" });
    const versus = within(advisor).getByRole("region", { name: "Empire" });
    expect(before(briefing, versus)).toBe(true);
    expect(within(advisor).getByRole("region", { name: "Shipyard" })).toBeInTheDocument();
  });

  it("sorts technology cards into colour columns and unit upgrades", () => {
    show();
    const column = (name: string) => within(screen.getByRole("group", { name }));
    expect(column("Biotic").getByRole("button", { name: "Neural Motivator" })).toBeInTheDocument();
    expect(column("Propulsion").getByRole("button", { name: "Antimass Deflectors" })).toBeInTheDocument();
    expect(column("Unit upgrades").getByRole("button", { name: "Carrier II" })).toBeInTheDocument();
    expect(column("Warfare").queryByRole("button")).not.toBeInTheDocument();
  });

  it("keeps the viewer's own unscored secret in the hand, not among the cards in play", () => {
    show();
    expect(
      within(screen.getByRole("list", { name: "Secret objectives" })).getByRole("button", {
        name: "Unveil Flagship",
      }),
    ).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Cards in play" })).not.toHaveTextContent("Unveil Flagship");
  });

  it("shows another player's public counts and never asks for their hand", async () => {
    const user = userEvent.setup();
    show();
    usePlayerHand.mockClear();
    const seatButton = screen.getByRole("button", { name: "Show The Nekro Virus" });
    expect(seatButton).toHaveTextContent("Nekro");
    expect(seatButton).toHaveTextContent("Bartek");
    expect(seatButton).toHaveTextContent("3");
    await user.click(seatButton);

    expect(seatButton).toHaveAttribute("aria-pressed", "true");
    const hand = within(screen.getByRole("region", { name: "Hand" }));
    expect(hand.getByRole("group", { name: "4 action cards" })).toBeInTheDocument();
    expect(hand.getByRole("group", { name: "2 secret objectives" })).toBeInTheDocument();
    expect(hand.getByRole("group", { name: "5 promissory notes" })).toBeInTheDocument();
    expect(hand.queryByRole("button")).not.toBeInTheDocument();
    expect(usePlayerHand).not.toHaveBeenCalled();
    expect(screen.getByRole("region", { name: "Opponent intel" })).toBeInTheDocument();
  });
});

describe("PlayerTab: the breakthrough lies with the faction's cards (T-0925)", () => {
  type Card = Partial<NonNullable<PlayerData["breakthrough"]>>;
  const withCards = (sol: Card, nekro: Card = {}) => {
    GAME.playerData = [
      { ...SOL, breakthrough: { breakthroughId: "solbt", ...sol } } as PlayerData,
      { ...NEKRO, breakthrough: { breakthroughId: "nekrobt", ...nekro } } as PlayerData,
    ];
  };
  afterEach(() => {
    GAME.playerData = [SOL, NEKRO];
    useSettingsStore.setState(useSettingsStore.getInitialState());
  });
  const faction = () => within(screen.getByRole("group", { name: "Faction cards" }));

  it.each<[string, Card, string | null]>([
    ["locked", { unlocked: false }, "Locked"],
    ["unlocked", { unlocked: true }, null],
    ["exhausted", { unlocked: true, exhausted: true }, "Exhausted"],
    ["flipped", { unlocked: true, flipped: true }, "On the unit card"],
    ["exhausted and flipped", { unlocked: true, exhausted: true, flipped: true }, "Exhausted, On the unit card"],
  ])("says that it is %s", (_, card, words) => {
    withCards(card);
    show();
    const chip = faction().getByRole("button", { name: /Bellum\s+Gloriosum/ });
    expect(chip.parentElement!.querySelector(":scope > small")?.textContent ?? null).toBe(words);
  });

  it("shows the trade goods stored on it and opens its card on a click", async () => {
    withCards({ unlocked: true, tradeGoodsStored: 3 });
    show();
    const chip = faction().getByRole("button", { name: /Bellum\s+Gloriosum/ });
    expect(chip).toHaveTextContent("3 TG");
    await userEvent.click(chip);
    expect(await screen.findByText(/When you prod/)).toBeInTheDocument();
  });

  it("stands there for another player too, and nowhere else on the page", async () => {
    withCards({ unlocked: true }, { unlocked: false });
    show();
    await userEvent.click(screen.getByRole("button", { name: "Show The Nekro Virus" }));
    expect(faction().getByRole("button", { name: /Valefar/ })).toBeInTheDocument();
    expect(faction().getByText("Locked")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /Valefar/ })).toHaveLength(1);
  });

  it("stays when the faction technologies are switched off in the settings", () => {
    withCards({ unlocked: true });
    useSettingsStore.setState((s) => ({ settings: { ...s.settings, showPlayerAreaFactionAbilities: false } }));
    show();
    expect(faction().getByRole("button", { name: /Bellum\s+Gloriosum/ })).toBeInTheDocument();
  });

  it("carries the action cards lying on Data Skimmer", () => {
    GAME.playerData = [
      { ...SOL, breakthrough: { breakthroughId: "ralnelbt", unlocked: true }, skimmedActionCards: ["sabo1"] } as PlayerData,
      NEKRO,
    ];
    show();
    expect(within(faction().getByRole("group", { name: "Action cards on Data Skimmer" })).getByText("Sabotage")).toBeInTheDocument();
  });

  it("has no row at all without a breakthrough, a technology or a note", () => {
    show();
    expect(screen.queryByRole("group", { name: "Faction cards" })).toBeNull();
  });
});
