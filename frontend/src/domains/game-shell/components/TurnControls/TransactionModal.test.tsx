/*
 * T-0751: the trading window never posts a side edit for a table that is gone. One in-flight
 * guard covers open/side/ready/close (the shared busy state also locks the table controls),
 * and placeholder data from an older transaction query key locks the controls until the fresh
 * view arrives. The backend 422 for a missing table stays; the UI must not provoke it.
 */
import { StrictMode, type ReactNode } from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { TransactionStateView } from "@/api/useBoardEditor";
import type { PlayerData } from "@/entities/data/types";
import { useAppStore } from "@/state/appStore";
import { TransactionModal } from "./TransactionModal";
import { EMPTY_SIDE } from "./TradingTable";

const mocks = vi.hoisted(() => ({
  tradeState: { data: undefined } as { data: unknown; isPlaceholderData?: boolean },
  hand: { data: undefined } as { data: unknown },
}));

// The real useBoardEditor runs (fetch is stubbed) so a rejected 422 post exercises the
// notice path exactly as production does; only the query data is mocked.
vi.mock("@/api/useBoardEditor", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/useBoardEditor")>()),
  useTransactionState: () => mocks.tradeState,
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => ({ data: { transactionTables: [] } }),
}));
vi.mock("@/domains/game-shell/components/SecretHand/usePlayerHand", () => ({
  usePlayerHand: () => mocks.hand,
}));
vi.mock("@/shared/ui/AppModal", () => ({
  AppModal: ({ children, footer }: { children?: ReactNode; footer?: ReactNode }) => (
    <div>
      {children}
      {footer}
    </div>
  ),
}));

const fetchMock = vi.fn();

const me = {
  discordId: "p1",
  color: "red",
  faction: "sol",
  planets: [],
  neighbors: [],
} as unknown as PlayerData;
const partner = {
  discordId: "p2",
  color: "blue",
  faction: "letnev",
  planets: [],
} as unknown as PlayerData;
const third = {
  discordId: "p3",
  color: "green",
  faction: "hacan",
  planets: [],
} as unknown as PlayerData;

function tableState(): TransactionStateView {
  return {
    tables: [
      {
        partner: "p2",
        partnerColor: "blue",
        mine: { ...EMPTY_SIDE, tradeGoods: 1, debtTokens: 1 },
        theirs: EMPTY_SIDE,
        myReady: false,
        theirReady: false,
        components: true,
        actionCards: true,
        extras: true,
        tradeHolder: false,
        tradePartner: false,
        dealComponents: true,
        prefilled: false,
      },
    ],
    partners: [],
    myPlanets: [],
    dealPlayers: [],
  };
}

function emptyState(): TransactionStateView {
  return { tables: [], partners: [], myPlanets: [], dealPlayers: [] };
}

function deferred<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

function okResponse(): Response {
  return { ok: true, status: 200, text: () => Promise.resolve("{}") } as unknown as Response;
}

function rejected422(detail = "There is no transaction table with this player."): Response {
  return {
    ok: false,
    status: 422,
    text: () => Promise.resolve(JSON.stringify({ detail })),
  } as unknown as Response;
}

function sideRequests() {
  return fetchMock.mock.calls.filter(([url]) => String(url).endsWith("/transactions/table/side"));
}

function requestBody(urlSuffix: string): unknown {
  const call = fetchMock.mock.calls.find(([url]) => String(url).endsWith(urlSuffix));
  const init = call?.[1] as RequestInit | undefined;
  return typeof init?.body === "string" ? JSON.parse(init.body) : undefined;
}

function renderModal(players: PlayerData[] = [me, partner]) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <StrictMode>
        <TransactionModal
          opened
          onClose={vi.fn()}
          gameId="g"
          me={me}
          players={players}
        />
      </StrictMode>
    </QueryClientProvider>,
  );
}

function chip(name: RegExp) {
  const picks = screen.getByRole("group", { name: "Players" });
  return within(picks).getByRole("button", { name });
}

beforeEach(() => {
  vi.clearAllMocks();
  useAppStore.getState().clearNotice();
  fetchMock.mockResolvedValue(okResponse());
  vi.stubGlobal("fetch", fetchMock);
  mocks.hand = { data: undefined };
  mocks.tradeState = { data: tableState(), isPlaceholderData: false };
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("TransactionModal table guard (T-0751)", () => {
  it("locks table controls and partner chips while Ready is in flight", async () => {
    const pending = deferred<Response>();
    fetchMock.mockReturnValue(pending.promise);
    renderModal();

    fireEvent.click(screen.getByRole("button", { name: "Ready" }));

    expect(requestBody("/transactions/table/ready")).toEqual({
      player_id: "p1",
      partner_id: "p2",
      ready: true,
    });
    const less = screen.getByRole("button", { name: "Less Debt tokens" });
    const more = screen.getByRole("button", { name: "More Debt tokens" });
    expect(less).toBeDisabled();
    expect(more).toBeDisabled();
    expect(chip(/letnev/i)).toBeDisabled();

    // The monkey case: clicking a side control while Ready is pending must not post table/side.
    fireEvent.click(more);
    expect(sideRequests()).toHaveLength(0);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    await act(async () => {
      pending.resolve(okResponse());
      await pending.promise;
    });
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "More Debt tokens" })).toBeEnabled(),
    );
  });

  it("drops the table view when the refetched state has no table and never posts a side", async () => {
    fetchMock.mockImplementation(() => {
      mocks.tradeState = { data: emptyState(), isPlaceholderData: false };
      return Promise.resolve(okResponse());
    });
    renderModal();
    const more = screen.getByRole("button", { name: "More Debt tokens" });

    fireEvent.click(screen.getByRole("button", { name: "Ready" }));

    await waitFor(() =>
      expect(screen.queryByRole("button", { name: "More Debt tokens" })).not.toBeInTheDocument(),
    );
    expect(screen.queryByRole("button", { name: "Ready" })).not.toBeInTheDocument();
    fireEvent.click(more);
    expect(sideRequests()).toHaveLength(0);
  });

  it("disables side controls and partner chips while the table view is placeholder data", () => {
    mocks.tradeState = { data: tableState(), isPlaceholderData: true };
    renderModal();

    expect(screen.getByRole("button", { name: "Less Debt tokens" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "More Debt tokens" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Ready" })).toBeDisabled();
    expect(chip(/letnev/i)).toBeDisabled();

    const more = screen.getByRole("button", { name: "More Debt tokens" });
    fireEvent.click(more);
    expect(sideRequests()).toHaveLength(0);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("sends one openTable for two fast partner chip clicks", () => {
    const pending = deferred<Response>();
    fetchMock.mockReturnValue(pending.promise);
    mocks.tradeState = { data: emptyState(), isPlaceholderData: false };
    renderModal([me, partner, third]);

    const second = chip(/letnev/i);
    const thirdChip = chip(/hacan/i);
    fireEvent.click(second);
    fireEvent.click(thirdChip);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(requestBody("/transactions/table/open")).toEqual({
      player_id: "p1",
      partner_id: "p2",
    });
  });

  it("disables TradeCard Add and In deal buttons while a table request is in flight", async () => {
    const pending = deferred<Response>();
    fetchMock.mockReturnValue(pending.promise);
    const state = tableState();
    state.tables[0].mine = { ...state.tables[0].mine, promissoryNote: "red_ceasefire" };
    mocks.tradeState = { data: state, isPlaceholderData: false };
    mocks.hand = { data: { promissoryNotes: ["red_ceasefire", "blue_ps"] } };
    renderModal();

    const inDeal = screen.getByRole("button", { name: /^Remove from deal:/ });
    const add = screen.getByRole("button", { name: /^Add to deal:/ });
    expect(inDeal).toBeEnabled();
    expect(add).toBeEnabled();

    fireEvent.click(screen.getByRole("button", { name: "Ready" }));

    expect(inDeal).toBeDisabled();
    expect(add).toBeDisabled();

    await act(async () => {
      pending.resolve(okResponse());
      await pending.promise;
    });
  });

  it("re-enables controls and shows the 422 notice when the table request is rejected", async () => {
    fetchMock.mockResolvedValue(rejected422());
    renderModal();

    fireEvent.click(screen.getByRole("button", { name: "Ready" }));

    await waitFor(() =>
      expect(screen.getByRole("button", { name: "More Debt tokens" })).toBeEnabled(),
    );
    expect(useAppStore.getState().notice).toEqual({
      text: "There is no transaction table with this player.",
      kind: "error",
    });
    expect(sideRequests()).toHaveLength(0);
  });
});
