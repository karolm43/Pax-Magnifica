import { QueryClient } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { prefetchGameDocument } from "@/api/usePlayerData";
import { PAX_CONTENT_SET } from "@/entities/data/officialSources";
import { getLeaderById } from "@/entities/lookup/leaders";
import {
  setVariantData,
  variantData,
  type VariantPayload,
} from "@/entities/lookup/variantData";

const PAX_PAYLOAD: VariantPayload = {
  variants: [PAX_CONTENT_SET],
  badges: {},
  entries: {
    leaders: { solagent: { id: "solagent", name: "PAX Agent" } },
  },
  decks: {},
};

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

function urlOf(input: RequestInfo | URL): string {
  if (typeof input === "string") return input;
  if (input instanceof URL) return input.href;
  return input.url;
}

afterEach(() => {
  vi.unstubAllGlobals();
  setVariantData(null);
});

describe("PAX data from the setup", () => {
  it("does not leak into an official game started afterwards", async () => {
    // The setup wizard applied the PAX content set before the game existed.
    setVariantData(PAX_PAYLOAD);
    expect(getLeaderById("solagent")?.name).toBe("PAX Agent");

    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = urlOf(input);
      if (url.endsWith("/web-data")) return json({ cardPool: { variants: [] } });
      return json({});
    });
    vi.stubGlobal("fetch", fetchMock);

    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    await prefetchGameDocument(client, "local");

    expect(variantData().entries).toEqual({});
    expect(getLeaderById("solagent")?.name).toBe("Evelyn DeLouis");
  });
});
