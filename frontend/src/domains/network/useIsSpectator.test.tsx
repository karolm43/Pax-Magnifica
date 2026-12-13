import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { useIsSpectator } from "./useIsSpectator";
import type { NetworkMe } from "./useNetworkMe";

const me = (over: Partial<NetworkMe>): NetworkMe => ({
  network: true,
  authenticated: true,
  player_id: null,
  host: false,
  ...over,
});

function setup(identity: NetworkMe) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() =>
      Promise.resolve(new Response(JSON.stringify(identity), { status: 200 })),
    ),
  );
  return renderHook(() => useIsSpectator(), {
    wrapper: ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        {children}
      </QueryClientProvider>
    ),
  });
}

describe("useIsSpectator", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    useAppStore.setState({ isSpectator: false });
  });

  it("is true for a seatless spectator and mirrors it into the app store", async () => {
    const { result } = setup(me({ spectator: true }));
    await waitFor(() => expect(result.current).toBe(true));
    expect(useAppStore.getState().isSpectator).toBe(true);
  });

  it("is false for a seated player and for local play", async () => {
    const seated = setup(me({ player_id: "p1" }));
    await waitFor(() => expect(seated.result.current).toBe(false));
    expect(useAppStore.getState().isSpectator).toBe(false);
  });
});
