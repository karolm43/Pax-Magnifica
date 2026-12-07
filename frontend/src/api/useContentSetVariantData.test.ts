import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import { createElement, type ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import {
  setVariantData,
  variantData,
  variantEntry,
  type VariantPayload,
} from "@/entities/lookup/variantData";
import { useContentSetVariantData } from "./useContentSetVariantData";

const PAYLOAD: VariantPayload = {
  variants: [PAX_CONTENT_SET],
  badges: { black_spectrum: "BSP" },
  entries: {
    technologies: { amd: { alias: "amd", text: "PAX Antimass Deflectors." } },
  },
  decks: {},
};

function mockFetch() {
  const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) =>
    Promise.resolve(
      new Response(JSON.stringify(PAYLOAD), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    ),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function wrapper(client: QueryClient) {
  return ({ children }: { children: ReactNode }) =>
    createElement(QueryClientProvider, { client }, children);
}

afterEach(() => {
  vi.unstubAllGlobals();
  setVariantData(null);
});

describe("useContentSetVariantData", () => {
  it("fetches the PAX content set and applies it to the lookups", async () => {
    const fetchMock = mockFetch();
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { result } = renderHook(() => useContentSetVariantData(true), {
      wrapper: wrapper(client),
    });

    expect(result.current.loading).toBe(true);
    await waitFor(() => expect(result.current.loading).toBe(false));

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe(
      `/bot/api/public/variant-data/${PAX_CONTENT_SET}`,
    );
    expect(variantEntry("technologies", "amd")?.text).toBe(
      "PAX Antimass Deflectors.",
    );
  });

  it("clears PAX data when switched off and re-applies the cached payload", async () => {
    const fetchMock = mockFetch();
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const { result, rerender } = renderHook(
      ({ pax }: { pax: boolean }) => useContentSetVariantData(pax),
      { initialProps: { pax: true }, wrapper: wrapper(client) },
    );
    await waitFor(() =>
      expect(variantEntry("technologies", "amd")).toBeDefined(),
    );

    rerender({ pax: false });
    expect(result.current.loading).toBe(false);
    expect(variantData().entries).toEqual({});

    // The query is cached (`staleTime: Infinity`), so `queryFn` does not run again; the hook
    // itself has to apply the cached payload during render.
    rerender({ pax: true });
    await waitFor(() =>
      expect(variantEntry("technologies", "amd")?.text).toBe(
        "PAX Antimass Deflectors.",
      ),
    );
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("fetches nothing when PAX is off and keeps the lookups official", () => {
    const fetchMock = mockFetch();
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    setVariantData(PAYLOAD);
    const { result } = renderHook(() => useContentSetVariantData(false), {
      wrapper: wrapper(client),
    });

    expect(result.current.loading).toBe(false);
    expect(fetchMock).not.toHaveBeenCalled();
    expect(variantData().entries).toEqual({});
  });
});
