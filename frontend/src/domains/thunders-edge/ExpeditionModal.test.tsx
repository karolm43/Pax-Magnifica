import { StrictMode, type ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SliceId, ThundersEdgeView } from "./useThundersEdge";

// T-0874: one expedition per turn - a window that may not perform one lets nothing be picked.
const DONE = "You already performed an expedition this turn.";
const CHECKING = /^Checking whether/;
const FAILED = /^Could not check whether/;
const mocks = vi.hoisted(() => ({
  gameState: {} as Record<string, unknown>,
  players: [] as Record<string, unknown>[],
}));

vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: mocks.gameState }) }));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => ({ playerData: mocks.players }) }));
vi.mock("@/domains/game-shell/components/SecretHand/usePlayerHand", () => ({
  usePlayerHand: () => ({ data: { actionCards: ["one", "two"], secretObjectives: ["hidden"] } }),
}));
vi.mock("@/domains/invasion/invasionUi", () => ({ usePlayerLook: () => () => ({ name: "Someone" }) }));
vi.mock("@/shared/ui/AppModal", () => ({
  AppModal: ({ children }: { children: ReactNode }) => <div role="dialog">{children}</div>,
}));

import { ExpeditionModal } from "./ExpeditionModal";

const SLICES: SliceId[] = ["actionCards", "secret", "techSkip", "tradeGoods"];
const view = (canPerform: boolean, blockReason = ""): Partial<ThundersEdgeView> => ({
  slices: SLICES.map((id) => ({ id, claimedBy: null })),
  canPerform,
  blockReason,
  payment: { resources: {}, influence: {}, tradeGoods: 3, specialtyPlanets: ["rock"] },
  players: { p1: "sol", p2: "hacan" },
});
const says = (body: unknown, status = 200) => () =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));
const silence = () => new Promise<Response>(() => {});
/** The server: the state of the module, and the expedition itself. */
const ask = vi.fn<() => Promise<Response>>();
const perform = vi.fn<() => Promise<Response>>();

let client: QueryClient;
const modal = () => (
  <StrictMode>
    <QueryClientProvider client={client}>
      <ExpeditionModal opened onClose={vi.fn()} gameId="local" playerId="p1" />
    </QueryClientProvider>
  </StrictMode>
);
const button = (name: string | RegExp) => screen.getByRole("button", { name });
const slice = () => button(/^action cards/i);
const claim = () => button(/claim slice/i);
const nothingToPick = () => {
  for (const each of screen.getAllByRole("button")) expect(each).toBeDisabled();
};
/** The window with the action-card slice chosen and paid for. */
async function openAndChoose() {
  const { rerender } = render(modal());
  await waitFor(() => expect(slice()).toBeEnabled());
  fireEvent.click(slice());
  fireEvent.click(button("one"));
  fireEvent.click(button("two"));
  expect(claim()).toBeEnabled();
  /** The game moves on: the window asks the server again. */
  return () => {
    mocks.gameState = { ...mocks.gameState };
    rerender(modal());
  };
}

beforeEach(() => {
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  mocks.gameState = { activeTurnPlayer: "red" };
  mocks.players = [
    { discordId: "p1", color: "red", faction: "sol" },
    { discordId: "p2", color: "blue", faction: "hacan" },
  ];
  ask.mockReset().mockImplementation(says(view(true)));
  perform.mockReset().mockImplementation(silence);
  vi.stubGlobal("fetch", (url: string) => (url.endsWith("/expeditions/perform") ? perform() : ask()));
});
afterEach(() => vi.unstubAllGlobals());

describe("ExpeditionModal: the server says no", () => {
  it("shows the reason and lets nothing be picked after an expedition", async () => {
    ask.mockImplementation(says(view(false, DONE)));
    render(modal());
    expect(await screen.findByText(DONE)).toBeInTheDocument();
    expect(slice()).toBeInTheDocument();
    nothingToPick();
  });

  it("clears a choice made before the block, for good", async () => {
    const change = await openAndChoose();
    ask.mockImplementation(says(view(false, DONE)));
    change();
    expect(await screen.findByText(DONE)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "one" })).toBeNull();
    nothingToPick();

    ask.mockImplementation(says(view(true)));
    change();
    await waitFor(() => expect(slice()).toBeEnabled());
    expect(slice()).not.toHaveAttribute("data-selected");
    expect(claim()).toBeDisabled();
  });

  it("does not take the next player's permission for the one who left it open", async () => {
    mocks.gameState = { activeTurnPlayer: "blue" };
    render(modal());
    expect(await screen.findByRole("button", { name: /^action cards/i })).toBeInTheDocument();
    await act(() => new Promise((done) => setTimeout(done, 20)));
    expect(screen.getByText("It is not your turn.")).toBeInTheDocument();
    nothingToPick();
  });

  it("does not say so while the player's own colour is not known", async () => {
    mocks.players = [];
    render(modal());
    await waitFor(() => expect(slice()).toBeEnabled());
    expect(screen.queryByText("It is not your turn.")).toBeNull();
  });
});

describe("ExpeditionModal: no fresh answer", () => {
  it("holds everything while asking again, and keeps the choice", async () => {
    const change = await openAndChoose();
    ask.mockImplementation(silence);
    change();
    expect(await screen.findByText(CHECKING)).toBeInTheDocument();
    expect(button("one")).toHaveAttribute("data-on");
    nothingToPick();
  });

  it("holds everything after a failed answer; a fresh yes makes the kept choice usable", async () => {
    const change = await openAndChoose();
    ask.mockImplementation(says({}, 500));
    change();
    expect(await screen.findByText(FAILED)).toBeInTheDocument();
    expect(button("one")).toHaveAttribute("data-on");
    nothingToPick();

    ask.mockImplementation(says(view(true)));
    change();
    await waitFor(() => expect(claim()).toBeEnabled());
    expect(slice()).toHaveAttribute("data-selected");
    expect(button("two")).toHaveAttribute("data-on");
  });

  it("gives the reason when the first answer failed", async () => {
    ask.mockImplementation(says({}, 500));
    render(modal());
    expect(await screen.findByText(FAILED)).toBeInTheDocument();
    nothingToPick();
  });
});

describe("ExpeditionModal: the expedition is under way", () => {
  it.each([
    [/^action cards/i, ["one", "two"]],
    [/^secret objective/i, ["hidden"]],
    [/^technology specialty/i, ["rock"]],
  ])("holds the payment of %s", async (name, picks) => {
    render(modal());
    await waitFor(() => expect(button(name)).toBeEnabled());
    fireEvent.click(button(name));
    for (const pick of picks) fireEvent.click(button(pick));
    fireEvent.click(claim());
    expect(perform).toHaveBeenCalledOnce();
    for (const pick of picks) expect(button(pick)).toBeDisabled();
    nothingToPick();
  });
});