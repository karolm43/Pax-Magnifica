/*
 * Player-visible exploration episode behaviour (T-0929 attempt 3): a snapshot in the middle
 * of an exploration must not unmount the window (Hide, a chosen unsent option and the drawn
 * cards survive); the next exploration, another game and an undo to before the exploration
 * never show the old cards.
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ExplorationView } from "./useExploration";

const mocks = vi.hoisted(() => ({
  gameId: "game-a",
  gameState: { activeExploration: { system: "000" }, productionGrant: null } as Record<
    string,
    unknown
  >,
  fetchJson: vi.fn(),
}));

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: mocks.gameId }) }));
vi.mock("@/api/fetchJson", () => ({ fetchJson: mocks.fetchJson }));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: mocks.gameState }) }));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => ({ tiles: {} }) }));
vi.mock("@/domains/invasion/invasionUi", () => ({
  usePlayerLook: () => () => ({ name: "Sol", rgb: "1 2 3" }),
}));
vi.mock("@/domains/network/useNetworkMe", () => ({ useCanActAsFaction: () => () => true }));
vi.mock("@/domains/dice/diceGate", () => ({ useAfterDice: () => true }));
vi.mock("@/entities/lookup/planets", () => ({
  getPlanetData: (id: string) =>
    ({
      atlas: { name: "Atlas" },
      lodor: { name: "Lodor" },
      corneeq: { name: "Corneeq" },
    })[id],
}));

import { ExplorationOverlay } from "./ExplorationOverlay";

const CARD = {
  cardId: "abandonedkeel1",
  name: "Abandoned Keel",
  deck: "industrial",
  resolution: "Instant",
  text: "Gain 2 trade goods.",
  flavorText: "",
};

const HAZARD = {
  cardId: "hrf7",
  name: "Hazardous Relic Fragment",
  deck: "hazardous",
  resolution: "Fragment",
  text: "This card enters your play area.",
  flavorText: "",
};

const ATTACH = {
  cardId: "propulsion",
  name: "Propulsion Research Facility",
  deck: "industrial",
  resolution: "Attach",
  text: "Attach to the planet.",
  flavorText: "",
};

const withCard = (card = CARD): ExplorationView => ({
  active: true,
  player: "sol",
  position: "000",
  queue: [],
  current: {
    planet: "atlas",
    card,
    options: [
      {
        id: "use",
        label: "Take the token",
        enabled: true,
        reason: "",
        params: [{ id: "fleet", label: "Fleet pool" }],
      },
      { id: "skip", label: "Decline", enabled: true, reason: "", params: [] },
    ],
  },
  log: [
    {
      planet: "lodor",
      deck: HAZARD.deck,
      card: HAZARD,
      summary: "",
      fate: "kept",
    },
  ],
  done: false,
});

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

const client = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });

function mount() {
  const queryClient = client();
  const element = () => (
    <QueryClientProvider client={queryClient}>
      <ExplorationOverlay />
    </QueryClientProvider>
  );
  const rendered = render(element());
  return { queryClient, ...rendered, rerenderOverlay: () => rendered.rerender(element()) };
}

beforeEach(() => {
  mocks.gameId = "game-a";
  mocks.gameState = { activeExploration: { system: "000" }, productionGrant: null };
  mocks.fetchJson.mockReset();
});

describe("ExplorationOverlay episode", () => {
  it("keeps Hide, a chosen unsent option and the drawn cards across a snapshot", async () => {
    const view = withCard();
    mocks.fetchJson.mockResolvedValueOnce(view);
    const { rerenderOverlay } = mount();
    await waitFor(() => expect(screen.getByText("Abandoned Keel")).toBeTruthy());
    expect(screen.getByText("Hazardous Relic Fragment")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Take the token" }));
    expect(screen.getByRole("button", { name: "Fleet pool" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    expect(screen.getByRole("button", { name: "Exploration - show" })).toBeTruthy();

    const pending = deferred<ExplorationView>();
    mocks.fetchJson.mockReturnValueOnce(pending.promise);
    mocks.gameState = { activeExploration: { system: "000" }, productionGrant: null };
    rerenderOverlay();
    await waitFor(() => expect(mocks.fetchJson).toHaveBeenCalledTimes(2));

    // The window did not unmount and pop open: it is still hidden while the fresh view loads.
    expect(screen.getByRole("button", { name: "Exploration - show" })).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();

    await act(async () => {
      pending.resolve(view);
      await pending.promise;
    });
    expect(screen.getByRole("button", { name: "Exploration - show" })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Exploration - show" }));
    expect(screen.getByRole("button", { name: "Fleet pool" })).toBeTruthy();
    expect(screen.getByText("Abandoned Keel")).toBeTruthy();
    expect(screen.getByText("Hazardous Relic Fragment")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Hide" })).toBeTruthy();
  });

  it("never shows old cards after an undo to before the exploration", async () => {
    mocks.fetchJson.mockResolvedValueOnce(withCard());
    const { rerenderOverlay } = mount();
    await waitFor(() => expect(screen.getByText("Abandoned Keel")).toBeTruthy());

    // Undo to before the exploration: no active exploration.
    mocks.gameState = { activeExploration: null, productionGrant: null };
    rerenderOverlay();
    expect(screen.queryByText("Abandoned Keel")).toBeNull();

    // Redo / a fresh exploration opens with a slow request: old cards must not flash.
    const pending = deferred<ExplorationView>();
    mocks.fetchJson.mockReturnValueOnce(pending.promise);
    mocks.gameState = { activeExploration: { system: "000" }, productionGrant: null };
    rerenderOverlay();
    await waitFor(() => expect(mocks.fetchJson).toHaveBeenCalledTimes(2));
    expect(screen.queryByText("Abandoned Keel")).toBeNull();
    expect(screen.queryByText("Hazardous Relic Fragment")).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();

    pending.resolve(withCard(ATTACH));
    await waitFor(() => expect(screen.getByText("Propulsion Research Facility")).toBeTruthy());
  });

  it("never shows old cards in the next exploration", async () => {
    mocks.fetchJson.mockResolvedValueOnce(withCard());
    const { rerenderOverlay } = mount();
    await waitFor(() => expect(screen.getByText("Abandoned Keel")).toBeTruthy());

    // Done / closed window, then the next exploration starts.
    mocks.gameState = { activeExploration: null, productionGrant: null };
    rerenderOverlay();
    const pending = deferred<ExplorationView>();
    mocks.fetchJson.mockReturnValueOnce(pending.promise);
    mocks.gameState = { activeExploration: { system: "000" }, productionGrant: null };
    rerenderOverlay();
    await waitFor(() => expect(mocks.fetchJson).toHaveBeenCalledTimes(2));
    expect(screen.queryByText("Abandoned Keel")).toBeNull();

    pending.resolve(withCard(ATTACH));
    await waitFor(() => expect(screen.getByText("Propulsion Research Facility")).toBeTruthy());
  });

  it("never shows old cards in another game", async () => {
    mocks.fetchJson.mockResolvedValueOnce(withCard());
    const { rerenderOverlay } = mount();
    await waitFor(() => expect(screen.getByText("Abandoned Keel")).toBeTruthy());

    const pending = deferred<ExplorationView>();
    mocks.fetchJson.mockReturnValueOnce(pending.promise);
    mocks.gameId = "game-b";
    rerenderOverlay();
    await waitFor(() => expect(mocks.fetchJson).toHaveBeenCalledTimes(2));
    expect(screen.queryByText("Abandoned Keel")).toBeNull();
    expect(screen.queryByText("Hazardous Relic Fragment")).toBeNull();

    pending.resolve(withCard(ATTACH));
    await waitFor(() => expect(screen.getByText("Propulsion Research Facility")).toBeTruthy());
  });
});
