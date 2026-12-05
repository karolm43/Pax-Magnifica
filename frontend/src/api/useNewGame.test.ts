import { afterEach, describe, expect, it, vi } from "vitest";
import { useSettingsStore } from "@/state/appStore";
import { createNewGame } from "./useNewGame";

type Body = {
  pax?: boolean;
  pax_shard_copies?: number;
  variants?: unknown;
};

function captureFetch() {
  const fetchMock = vi.fn(
    (_input: RequestInfo | URL, _init?: RequestInit) =>
      Promise.resolve(new Response("", { status: 200 })),
  );
  vi.stubGlobal("fetch", fetchMock);
  const body = () =>
    JSON.parse(fetchMock.mock.calls[0][1]?.body as string) as Body;
  return { fetchMock, body };
}

afterEach(() => {
  vi.unstubAllGlobals();
  useSettingsStore.getState().updateSettings({ paxDefault: false, paxShardCopies: 3 });
});

describe("createNewGame", () => {
  it("sends the menu's PAX default as pax + pax_shard_copies, never variants", async () => {
    useSettingsStore.getState().updateSettings({ paxDefault: true, paxShardCopies: 2 });
    const { body } = captureFetch();
    await createNewGame({ players: [] });
    const payload = body();
    expect(payload.pax).toBe(true);
    expect(payload.pax_shard_copies).toBe(2);
    expect(payload.variants).toBeUndefined();
  });

  it("lets the setup wizard override the default", async () => {
    useSettingsStore.getState().updateSettings({ paxDefault: true, paxShardCopies: 3 });
    const { body } = captureFetch();
    await createNewGame({ players: [], pax: false });
    expect(body().pax).toBe(false);
  });

  it("sends the setup's shard copies for a PAX game", async () => {
    const { body } = captureFetch();
    await createNewGame({ players: [], pax: true, pax_shard_copies: 1 });
    expect(body().pax).toBe(true);
    expect(body().pax_shard_copies).toBe(1);
  });
});
