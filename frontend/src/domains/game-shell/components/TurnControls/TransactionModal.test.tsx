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
  gameState: {
    data: {
      transactionTables: [
        { opener: "p1", partner: "p2", ready: [], prefilled: false, stamp: 7 },
      ],
    },
  } as { data: unknown },
}));

// The real useBoardEditor runs (fetch is stubbed) so a rejected 422 post exercises the
// notice path exactly as production does; only the query data is mocked.
vi.mock("@/api/useBoardEditor", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/api/useBoardEditor")>()),
  useTransactionState: () => mocks.tradeState,
}));
vi.mock("@/api/useGameState", () => ({
  useGameState: () => mocks.gameState,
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
  tg: 5,
  commodities: 2,
  commoditiesTotal: 2,
} as unknown as PlayerData;
const partner = {
  discordId: "p2",
  color: "blue",
  faction: "letnev",
  planets: [],
  tg: 5,
  commodities: 2,
  commoditiesTotal: 2,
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

function renderModal(players: PlayerData[] = [me, partner], meData: PlayerData = me) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const tree = () => (
    <QueryClientProvider client={client}>
      <StrictMode>
        <TransactionModal
          opened
          onClose={vi.fn()}
          gameId="g"
          me={meData}
          players={players}
        />
      </StrictMode>
    </QueryClientProvider>
  );
  const view = render(tree());
  return { ...view, client, again: () => view.rerender(tree()) };
}

function debtReturnBodies(): unknown[] {
  return fetchMock.mock.calls
    .filter(([url]) => String(url).endsWith("/debt/return"))
    .map(([, init]) => {
      const body = (init as RequestInit | undefined)?.body;
      return typeof body === "string" ? (JSON.parse(body) as unknown) : null;
    });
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
      stamp: 7,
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

  it("refreshes the table view after a stale-stamp Ready is refused", async () => {
    fetchMock.mockResolvedValue(rejected422("The table changed - refresh and try again."));
    const { client } = renderModal();
    const invalidate = vi.spyOn(client, "invalidateQueries");

    fireEvent.click(screen.getByRole("button", { name: "Ready" }));

    await waitFor(() =>
      expect(screen.getByRole("button", { name: "More Debt tokens" })).toBeEnabled(),
    );
    expect(useAppStore.getState().notice).toEqual({
      text: "The table changed - refresh and try again.",
      kind: "error",
    });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ["transactionState"] });
    expect(requestBody("/transactions/table/ready")).toEqual({
      player_id: "p1",
      partner_id: "p2",
      ready: true,
      stamp: 7,
    });
  });
});

describe("Trade per-field edits and owner-removable requests (T-0864 rework)", () => {
  const meWithDebts = {
    ...me,
    debtTokens: { blue: { tg: 2, commodities: 3 } },
  } as unknown as PlayerData;

  it("shows a requested note the owner lacks as a removable card", async () => {
    const state = tableState();
    state.tables[0].mine = { ...EMPTY_SIDE, tradeGoods: 1, promissoryNote: "blue_an" };
    mocks.tradeState = { data: state, isPlaceholderData: false };
    mocks.hand = { data: { promissoryNotes: ["red_ceasefire"], actionCards: [] } };
    renderModal();

    const remove = screen.getByRole("button", { name: /^Remove from deal:/ });
    fireEvent.click(remove);

    await waitFor(() => expect(sideRequests()).toHaveLength(1));
    const body = requestBody("/transactions/table/side") as {
      target_player_id: string;
      side: Record<string, unknown>;
    };
    expect(body.target_player_id).toBe("p1");
    expect(body.side).toEqual({ promissory_note: null });
  });

  it("edits another own field while the missing request stands (sends only that field)", async () => {
    const state = tableState();
    state.tables[0].mine = { ...EMPTY_SIDE, tradeGoods: 1, promissoryNote: "blue_an" };
    mocks.tradeState = { data: state, isPlaceholderData: false };
    mocks.hand = { data: { promissoryNotes: [], actionCards: [] } };
    renderModal();

    fireEvent.click(screen.getByRole("button", { name: "More Trade goods" }));

    await waitFor(() => expect(sideRequests()).toHaveLength(1));
    const body = requestBody("/transactions/table/side") as {
      side: Record<string, unknown>;
    };
    expect(body.side).toEqual({ trade_goods: 2 });
  });

  it("returns one debt kind at a time with the right kind", async () => {
    renderModal([me, partner], meWithDebts);

    expect(screen.getByText(/letnev owes you 2 trade goods/)).toBeInTheDocument();
    expect(screen.getByText(/letnev owes you 3 commodities/)).toBeInTheDocument();
    fireEvent.click(
      screen.getByRole("button", { name: "Return 1 commodities from letnev" }),
    );

    await waitFor(() => expect(debtReturnBodies()).toHaveLength(1));
    expect(debtReturnBodies()).toEqual([
      { issuer_id: "p2", holder_id: "p1", count: 1, kind: "commodities" },
    ]);
  });

  it("returns all of a single debt kind with the right kind", async () => {
    renderModal([me, partner], meWithDebts);

    fireEvent.click(
      screen.getByRole("button", { name: "Return all commodities from letnev" }),
    );

    await waitFor(() => expect(debtReturnBodies()).toHaveLength(1));
    expect(debtReturnBodies()).toEqual([
      { issuer_id: "p2", holder_id: "p1", count: 3, kind: "commodities" },
    ]);
  });

  it("Return all returns every kind of a mixed debt", async () => {
    renderModal([me, partner], meWithDebts);

    fireEvent.click(screen.getByRole("button", { name: "Return all from letnev" }));

    await waitFor(() => expect(debtReturnBodies()).toHaveLength(2));
    expect(debtReturnBodies()).toEqual([
      { issuer_id: "p2", holder_id: "p1", count: 2, kind: "tg" },
      { issuer_id: "p2", holder_id: "p1", count: 3, kind: "commodities" },
    ]);
  });
});

describe("Trade request editor (T-0864)", () => {
  function requestState() {
    const state = tableState();
    state.tables[0].partnerNoteCatalog = ["blue_sftt", "blue_ps"];
    return state;
  }

  it("asks the partner for trade goods on their column without touching the hand", async () => {
    mocks.tradeState = { data: requestState(), isPlaceholderData: false };
    mocks.hand = { data: { promissoryNotes: ["red_ceasefire"], actionCards: [] } };
    renderModal();

    const request = screen.getByRole("group", { name: "You get" });
    expect(within(request).getByRole("group", { name: "Their trade goods" })).toBeInTheDocument();
    fireEvent.click(within(request).getByRole("button", { name: "More Their trade goods" }));

    await waitFor(() => expect(sideRequests()).toHaveLength(1));
    const body = requestBody("/transactions/table/side") as {
      player_id: string;
      partner_id: string;
      target_player_id: string;
      side: Record<string, unknown>;
    };
    expect(body.player_id).toBe("p1");
    expect(body.partner_id).toBe("p2");
    expect(body.target_player_id).toBe("p2");
    expect(body.side).toEqual({ trade_goods: 1 });
  });

  it("requests a note only from the partner's catalogue, never their real hand", async () => {
    mocks.tradeState = { data: requestState(), isPlaceholderData: false };
    mocks.hand = { data: { promissoryNotes: ["red_ceasefire"], actionCards: [] } };
    renderModal();

    const catalogue = screen.getByRole("group", { name: "Their note catalogue" });
    const adds = within(catalogue).getAllByRole("button", { name: /^Add to deal:/ });
    expect(adds).toHaveLength(2); // only the catalogue entries, not the viewer's hand
    fireEvent.click(adds[0]);

    await waitFor(() => expect(sideRequests()).toHaveLength(1));
    const body = requestBody("/transactions/table/side") as {
      target_player_id: string;
      side: Record<string, unknown>;
    };
    expect(body.target_player_id).toBe("p2");
    expect(body.side).toEqual({ promissory_note: "blue_sftt" });
  });

  it("puts a promise row on the viewer's own side and counts it as non-empty", async () => {
    mocks.tradeState = { data: requestState(), isPlaceholderData: false };
    renderModal();

    const promises = screen.getByRole("group", { name: "Promised for later" });
    fireEvent.click(within(promises).getByRole("button", { name: "More Promised TG" }));

    await waitFor(() => expect(sideRequests()).toHaveLength(1));
    const body = requestBody("/transactions/table/side") as {
      target_player_id: string;
      side: Record<string, unknown>;
    };
    expect(body.target_player_id).toBe("p1");
    expect(body.side).toEqual({ promised_tg: 1 });
  });
});

describe("opened for one player (T-0889)", () => {
  const opens = () => fetchMock.mock.calls.filter(([url]) => String(url).endsWith("/transactions/table/open"));
  beforeEach(() => useAppStore.setState({ playerTalk: null }));

  it("sits down with that player once, also under StrictMode", () => {
    mocks.tradeState = { data: emptyState(), isPlaceholderData: false };
    useAppStore.getState().talkTo("p3", "trade");
    renderModal([me, partner, third]);
    expect(opens()).toHaveLength(1);
    expect(requestBody("/transactions/table/open")).toEqual({ player_id: "p1", partner_id: "p3" });
    expect(chip(/hacan/i)).toHaveAttribute("aria-pressed", "true");
    expect(useAppStore.getState().playerTalk).toBeNull();
  });

  it("uses the table that is already there (an agreed proposal fills one in)", () => {
    useAppStore.getState().talkTo("p2", "trade");
    renderModal([me, partner, third]);
    expect(screen.getByRole("button", { name: "Ready" })).toBeEnabled();
    expect(opens()).toHaveLength(0);
  });

  it("waits for the fresh view, and also works when the window is open already", () => {
    mocks.tradeState = { data: emptyState(), isPlaceholderData: true };
    const { again } = renderModal([me, partner, third]);
    act(() => useAppStore.getState().talkTo("p3", "trade"));
    expect(opens()).toHaveLength(0);
    expect(useAppStore.getState().playerTalk).toEqual({ partner: "p3", topic: "trade" });
    mocks.tradeState = { data: emptyState(), isPlaceholderData: false };
    again();
    expect(opens()).toHaveLength(1);
    expect(useAppStore.getState().playerTalk).toBeNull();
  });

  it("a talk goes to the window that is open, whoever opened it, and opens no second one", () => {
    useAppStore.setState({ transactionOpen: false });
    const { unmount } = renderModal([me, partner, third]);
    act(() => useAppStore.getState().talkTo("p3", "trade"));
    expect(useAppStore.getState().transactionOpen).toBe(false);
    expect(opens()).toHaveLength(1);
    unmount();
    act(() => useAppStore.getState().talkTo("p3", "trade"));
    expect(useAppStore.getState().transactionOpen).toBe(true);
  });
});
