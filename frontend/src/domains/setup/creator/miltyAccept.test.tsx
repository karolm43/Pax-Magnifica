/*
 * The Milty accept sequence (T-0535 attempt 2) with a mocked fetch: commit
 * settings -> open invite-only -> first draft PUT (carrying `miltySettings`)
 * -> miltyAccept -> flip `listed`. A 422 closes the lobby again (never left
 * listed) and propagates; concurrent calls (double click / StrictMode)
 * run the sequence exactly once.
 */
import { StrictMode, type ReactNode } from "react";
import { QueryClient, QueryClientProvider, useQueryClient } from "@tanstack/react-query";
import { renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useLobbyActions } from "@/domains/network/useLobby";
import { putInitialDraft } from "@/domains/network/setupSync";
import { DEFAULT_LOBBY_SETTINGS } from "../room/lobbySettings";
import { useSetupStore } from "../useSetupStore";
import type { CreatorValue } from "./creatorModel";
import { MILTY_DEFAULTS, type MiltyProposal } from "./miltySettings";
import { runMiltyAccept, type MiltyAcceptDeps } from "./miltyAccept";

const VIEW = {
  open: true,
  name: "Friday",
  host_name: "Host",
  listed: false,
  members: [],
  game_started: false,
  addresses: [],
  save_name: null,
};

function creatorValue(listed: boolean): CreatorValue {
  return {
    lobbyName: "Friday",
    listed,
    lobbyType: "milty",
    factionMode: "choose",
    playerCount: 6,
    pax: false,
    paxShardCopies: 3,
    vpsToWin: 10,
    undoPolicy: "everyone",
    clock: { ...DEFAULT_LOBBY_SETTINGS.clock },
    factionPool: null,
    drawTwo: false,
    mapString: "",
    speakerIndex: null,
    miltySettings: {
      sliceCount: 7,
      factionCount: 9,
      bans: false,
      sliceSettings: { ...MILTY_DEFAULTS.sliceSettings },
    },
  };
}

const PROPOSAL: MiltyProposal = {
  slices: [
    {
      tiles: ["101", "102", "103", "104", "105"],
      value: 11,
      breakdown: [],
      optimal: { resources: 5, influence: 4, flex: 2 },
      features: {
        alpha: 0,
        beta: 0,
        otherWormholes: [],
        legendary: [],
        techSpecialties: [],
        anomalies: [],
      },
    },
  ],
  factions: ["sol"],
  maxSliceCount: 11,
  seed: 1,
};

type Call = { method: string; path: string; body: Record<string, unknown> | undefined };

function stubFetch(acceptStatus = 200) {
  const calls: Call[] = [];
  const fetchMock = (
    path: string,
    init?: { method?: string; body?: string },
  ): Promise<Response> => {
    const body = init?.body ? (JSON.parse(init.body) as Record<string, unknown>) : undefined;
    calls.push({ method: init?.method ?? "GET", path: String(path), body });
    if (String(path).includes("/lobby/milty/accept") && acceptStatus !== 200) {
      return Promise.resolve(
        new Response(JSON.stringify({ detail: "accept refused by the server" }), {
          status: acceptStatus,
        }),
      );
    }
    return Promise.resolve(new Response(JSON.stringify(VIEW), { status: 200 }));
  };
  vi.stubGlobal("fetch", vi.fn(fetchMock));
  return calls;
}

function renderDeps(strict = false) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>
      {strict ? <StrictMode>{children}</StrictMode> : children}
    </QueryClientProvider>
  );
  return renderHook(
    (): MiltyAcceptDeps => {
      const actions = useLobbyActions();
      const queryClient = useQueryClient();
      return {
        open: actions.open,
        close: actions.close,
        accept: actions.miltyAccept,
        putInitialDraft: () => putInitialDraft(queryClient),
      };
    },
    { wrapper },
  );
}

const describeCall = (call: Call): string => {
  if (call.path.includes("/lobby/milty/accept")) return "accept";
  if (call.path.includes("/lobby/draft")) return "PUT draft";
  if (call.path.includes("/lobby/close")) return "close";
  if (call.path.includes("/lobby/open")) {
    return call.body?.listed === true ? "open listed" : "open unlisted";
  }
  return call.path;
};

beforeEach(() => {
  useSetupStore.getState().reset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("runMiltyAccept", () => {
  it("opens unlisted, PUTs miltySettings, accepts, then flips listed — in order, once", async () => {
    const calls = stubFetch();
    const { result } = renderDeps();
    const value = creatorValue(true);

    await runMiltyAccept(result.current, value, PROPOSAL, "Host");

    expect(calls.map(describeCall)).toEqual([
      "open unlisted",
      "PUT draft",
      "accept",
      "open listed",
    ]);
    const openBody = calls[0]?.body;
    expect(openBody).toMatchObject({ reset: true, listed: false, name: "Friday" });
    const putBody = calls[1]?.body?.draft as { miltySettings?: unknown; lobbyType?: string };
    expect(putBody.lobbyType).toBe("milty");
    expect(putBody.miltySettings).toEqual(value.miltySettings);
    const acceptBody = calls[2]?.body;
    expect(acceptBody).toMatchObject({ sliceCount: 7, factionCount: 9, bans: false });
    expect(acceptBody?.slices).toEqual([["101", "102", "103", "104", "105"]]);
    expect(acceptBody?.factions).toEqual(["sol"]);
    // The settings were committed to the store before the PUT.
    expect(useSetupStore.getState().miltySettings).toEqual(value.miltySettings);
    expect(useSetupStore.getState().lobbyType).toBe("milty");
  });

  it("an invite-only creator never flips listed", async () => {
    const calls = stubFetch();
    const { result } = renderDeps();

    await runMiltyAccept(result.current, creatorValue(false), PROPOSAL, "Host");

    expect(calls.map(describeCall)).toEqual(["open unlisted", "PUT draft", "accept"]);
  });

  it("concurrent calls (double click under StrictMode) run the sequence exactly once", async () => {
    const calls = stubFetch();
    const { result } = renderDeps(true);
    const value = creatorValue(true);

    await Promise.all([
      runMiltyAccept(result.current, value, PROPOSAL, "Host"),
      runMiltyAccept(result.current, value, PROPOSAL, "Host"),
    ]);

    expect(calls.map(describeCall)).toEqual([
      "open unlisted",
      "PUT draft",
      "accept",
      "open listed",
    ]);
  });

  it("accept 422 closes the lobby again, never lists it, and propagates the error", async () => {
    const calls = stubFetch(422);
    const { result } = renderDeps();

    await expect(
      runMiltyAccept(result.current, creatorValue(true), PROPOSAL, "Host"),
    ).rejects.toThrow(/accept refused/);

    expect(calls.map(describeCall)).toEqual([
      "open unlisted",
      "PUT draft",
      "accept",
      "close",
    ]);
    expect(calls.some((c) => c.body?.listed === true)).toBe(false);
  });
});
