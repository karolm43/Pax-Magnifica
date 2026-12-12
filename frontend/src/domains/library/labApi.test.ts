import { afterEach, describe, expect, it, vi } from "vitest";
import {
  fetchLabIndex,
  labGameUrl,
  loadLab,
  openLabGame,
  type LabEntry,
} from "./labApi";

const ENTRY: LabEntry = {
  file: "abilities__ambush__test.db",
  test: "tests/factions/test_flows_mentak.py::test_ambush_na_starcie_walki",
  seat: "p1",
  content: "official",
  name: "abilities__ambush__test_ambush_na_starcie_walki-d182ab78",
};

/** The shape of the module's `fetch` calls (URL + optional init). */
type LabFetch = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function urlOf(input: RequestInfo | URL): string {
  if (typeof input === "string") return input;
  if (input instanceof URL) return input.href;
  return input.url;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("card lab API", () => {
  it("reads the index from /bot/lab", async () => {
    const index = { "abilities:ambush": [ENTRY] };
    const fetchMock = vi.fn<LabFetch>(() => Promise.resolve(json(index)));
    vi.stubGlobal("fetch", fetchMock);

    expect(await fetchLabIndex()).toEqual(index);
    expect(urlOf(fetchMock.mock.calls[0][0])).toBe("/bot/lab");
  });

  it("loads one component's save and answers with its seat and content set", async () => {
    const fetchMock = vi.fn<LabFetch>(() =>
      Promise.resolve(json({ seat: "p2", content: "pax" })),
    );
    vi.stubGlobal("fetch", fetchMock);

    expect(await loadLab("abilities:ambush")).toEqual({ seat: "p2", content: "pax" });

    const [input, init] = fetchMock.mock.calls[0];
    expect(urlOf(input)).toBe("/bot/lab/load");
    expect(init?.method).toBe("POST");
    expect(init?.body).toBe(
      JSON.stringify({ component_key: "abilities:ambush", index: 0 }),
    );
  });

  it("picks among a component's saves by index", async () => {
    const fetchMock = vi.fn<LabFetch>(() =>
      Promise.resolve(json({ seat: "p1", content: "official" })),
    );
    vi.stubGlobal("fetch", fetchMock);

    await loadLab("abilities:ambush", 1);
    expect(fetchMock.mock.calls[0][1]?.body).toBe(
      JSON.stringify({ component_key: "abilities:ambush", index: 1 }),
    );
  });

  it("fails with the server's message (a network game answers 409)", async () => {
    const detail =
      "The card lab replaces the whole game file and its seats, so it is disabled in a network game; load it on the host's local server instead.";
    vi.stubGlobal(
      "fetch",
      vi.fn<LabFetch>(() => Promise.resolve(json({ detail }, 409))),
    );

    await expect(loadLab("abilities:ambush")).rejects.toThrow(detail);
  });

  it("an empty error body shows a clean fallback, never the raw status", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn<LabFetch>(() =>
        Promise.resolve(new Response("", { status: 500, statusText: "Internal Server Error" })),
      ),
    );

    const error = await loadLab("abilities:ambush").catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(Error);
    expect((error as Error).message).toBe(
      "The server hit an unexpected error - try again.",
    );
    expect((error as Error).message).not.toContain("500");
    expect((error as Error).message).not.toContain("Internal Server Error");
  });
});

describe("opening the lab game", () => {
  it("puts the seat in the URL the shell reads at boot", () => {
    expect(labGameUrl("p2")).toBe("/game?seat=p2");
    // No seat: an EMPTY parameter clears a seat remembered from an earlier session.
    expect(labGameUrl(null)).toBe("/game?seat=");
  });

  it("navigates to that URL", () => {
    const navigate = vi.fn();
    openLabGame("p2", navigate);
    expect(navigate).toHaveBeenCalledWith("/game?seat=p2");
  });
});
