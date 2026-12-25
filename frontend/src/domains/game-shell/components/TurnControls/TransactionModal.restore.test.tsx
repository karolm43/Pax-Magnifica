// T-0889: a minimized transaction window comes back when the player asks for a trade (portrait, Agree). Real AppModal.
import { StrictMode } from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, expect, it, vi } from "vitest";
import type { PlayerData } from "@/entities/data/types";
import { AppModal } from "@/shared/ui/AppModal";
import { useAppStore } from "@/state/appStore";
import { TransactionModal } from "./TransactionModal";

vi.mock("@/api/useBoardEditor", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/useBoardEditor")>()),
  useTransactionState: () => ({ data: { tables: [], partners: [], myPlanets: [], dealPlayers: [] }, isPlaceholderData: false }),
}));
vi.mock("@/api/useGameState", () => ({ useGameState: () => ({ data: {} }) }));

const PLAYERS = [
  { discordId: "p1", color: "red", faction: "sol" },
  { discordId: "p2", color: "blue", faction: "letnev" },
] as unknown as PlayerData[];
const screenWith = (other: boolean) => (
  <StrictMode>
    <QueryClientProvider client={new QueryClient()}>
      <TransactionModal opened onClose={vi.fn()} gameId="g" me={PLAYERS[0]} players={PLAYERS} />
      <AppModal floating minimizable opened={other} onClose={vi.fn()} title="Another decision">x</AppModal>
    </QueryClientProvider>
  </StrictMode>
);
const trade = () => act(() => useAppStore.getState().talkTo("p2", "trade"));

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response("{}"))));
  useAppStore.setState({ playerTalk: null, transactionOpen: false });
});

it("comes back from its pill, every time", async () => {
  render(screenWith(false));
  for (let i = 0; i < 2; i++) {
    fireEvent.click(screen.getByRole("button", { name: "Minimize to see the board" }));
    expect(screen.queryByRole("dialog", { name: "Transaction" })).not.toBeInTheDocument();
    trade();
    expect(await screen.findByRole("dialog", { name: "Transaction" })).toBeInTheDocument();
  }
});

it("comes to the front when it waits behind another window", () => {
  render(screenWith(true));
  expect(screen.queryByRole("dialog", { name: "Transaction" })).not.toBeInTheDocument();
  trade();
  expect(screen.getByRole("dialog", { name: "Transaction" })).toBeInTheDocument();
});