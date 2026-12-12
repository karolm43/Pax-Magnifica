import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook } from "@testing-library/react";
import { createElement, type ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useAppStore } from "@/state/appStore";
import { useTechnologyAbilityUse } from "@/api/useTechnology";

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return createElement(QueryClientProvider, { client }, children);
}

function mockFetchError(status: number, body: string) {
  const fetchMock = vi.fn(() => Promise.resolve(new Response(body, { status, statusText: "Error" })));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
  useAppStore.getState().clearNotice();
});

describe("useTechnologyAbilityUse errors", () => {
  it("a validation list detail reaches the notice as one sentence, never raw JSON", async () => {
    mockFetchError(
      422,
      JSON.stringify({
        detail: [{ loc: ["body", "tech_id"], msg: "Field required", type: "missing" }],
      }),
    );
    const { result } = renderHook(() => useTechnologyAbilityUse(), { wrapper });
    await expect(result.current("p1", "neuroglaive", {})).rejects.toThrow(
      "tech_id: Field required",
    );
    expect(useAppStore.getState().notice).toEqual({
      text: "tech_id: Field required",
      kind: "error",
    });
  });

  it("a non-JSON body shows a generic sentence in the notice, never the body or the code", async () => {
    mockFetchError(500, "<html>boom secret internals</html>");
    const { result } = renderHook(() => useTechnologyAbilityUse(), { wrapper });
    await expect(result.current("p1", "neuroglaive", {})).rejects.toThrow(
      "The server hit an unexpected error - try again.",
    );
    expect(useAppStore.getState().notice?.text).toBe(
      "The server hit an unexpected error - try again.",
    );
    expect(useAppStore.getState().notice?.text).not.toContain("boom");
    expect(useAppStore.getState().notice?.text).not.toContain("500");
  });
});
