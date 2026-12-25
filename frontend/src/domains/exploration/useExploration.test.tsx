import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { useExploration, type ExplorationView } from "./useExploration";

const mocks = vi.hoisted(() => ({ fetchJson: vi.fn() }));

vi.mock("@/api/fetchJson", () => ({ fetchJson: mocks.fetchJson }));

const view = (position: string): ExplorationView => ({
  active: true,
  player: "sol",
  position,
  queue: [],
  current: null,
  log: [],
  done: false,
});

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

const makeClient = () =>
  new QueryClient({ defaultOptions: { queries: { retry: false } } });

const wrapperFor = (client: QueryClient) =>
  function Wrapper({ children }: { children: ReactNode }) {
    return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
  };

describe("useExploration", () => {
  it("keeps the last view while a new snapshot refreshes inside one exploration", async () => {
    const first = view("000");
    const second = view("001");
    const client = makeClient();
    mocks.fetchJson.mockReset().mockResolvedValueOnce(first);
    const { result, rerender } = renderHook(
      ({ gameId, open }: { gameId: string; open: boolean }) => useExploration(gameId, open),
      { wrapper: wrapperFor(client), initialProps: { gameId: "game-a", open: true } },
    );
    await waitFor(() => expect(result.current.data).toEqual(first));

    const pending = deferred<ExplorationView>();
    mocks.fetchJson.mockReturnValueOnce(pending.promise);
    act(() => {
      void client.invalidateQueries({ queryKey: ["exploration"] });
    });
    await waitFor(() => expect(mocks.fetchJson).toHaveBeenCalledTimes(2));
    expect(result.current.data).toEqual(first);

    rerender({ gameId: "game-a", open: true });
    expect(mocks.fetchJson).toHaveBeenCalledTimes(2);
    pending.resolve(second);
    await waitFor(() => expect(result.current.data).toEqual(second));
  });

  it("shares one query between the overlay and the guide, with one fetch per snapshot", async () => {
    const first = view("000");
    const second = view("001");
    const client = makeClient();
    mocks.fetchJson.mockReset().mockResolvedValueOnce(first);
    const wrapper = wrapperFor(client);
    const overlay = renderHook(() => useExploration("game-a", true), { wrapper });
    const guide = renderHook(() => useExploration("game-a", true), { wrapper });
    await waitFor(() => expect(overlay.result.current.data).toEqual(first));
    await waitFor(() => expect(guide.result.current.data).toEqual(first));
    expect(mocks.fetchJson).toHaveBeenCalledTimes(1);

    const pending = deferred<ExplorationView>();
    mocks.fetchJson.mockReturnValueOnce(pending.promise);
    act(() => {
      void client.invalidateQueries({ queryKey: ["exploration"] });
    });
    await waitFor(() => expect(mocks.fetchJson).toHaveBeenCalledTimes(2));
    expect(overlay.result.current.data).toEqual(first);
    expect(guide.result.current.data).toEqual(first);
    pending.resolve(second);
    await waitFor(() => expect(overlay.result.current.data).toEqual(second));
    await waitFor(() => expect(guide.result.current.data).toEqual(second));
  });

  it("gives the next exploration and another game their own cache entry", async () => {
    const first = view("000");
    const second = view("001");
    const other = view("002");
    const client = makeClient();
    mocks.fetchJson.mockReset().mockResolvedValueOnce(first);
    const { result, rerender } = renderHook(
      ({ gameId, open }: { gameId: string; open: boolean }) => useExploration(gameId, open),
      { wrapper: wrapperFor(client), initialProps: { gameId: "game-a", open: true } },
    );
    await waitFor(() => expect(result.current.data).toEqual(first));
    const firstKey = client.getQueryCache().getAll().at(-1)?.queryKey;

    rerender({ gameId: "game-a", open: false });
    const pending = deferred<ExplorationView>();
    mocks.fetchJson.mockReturnValueOnce(pending.promise);
    rerender({ gameId: "game-a", open: true });
    await waitFor(() => expect(mocks.fetchJson).toHaveBeenCalledTimes(2));
    pending.resolve(second);
    await waitFor(() => expect(result.current.data).toEqual(second));
    expect(client.getQueryCache().getAll().at(-1)?.queryKey).not.toEqual(firstKey);

    const otherPending = deferred<ExplorationView>();
    mocks.fetchJson.mockReturnValueOnce(otherPending.promise);
    rerender({ gameId: "game-b", open: true });
    await waitFor(() => expect(mocks.fetchJson).toHaveBeenCalledTimes(3));
    otherPending.resolve(other);
    await waitFor(() => expect(result.current.data).toEqual(other));
    expect(client.getQueryCache().getAll().some((q) => q.queryKey[1] === "game-b")).toBe(true);
  });
});
