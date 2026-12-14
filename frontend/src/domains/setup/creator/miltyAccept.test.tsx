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
import {
  createMiltyPrepareState,
  discardPreparedMilty,
  runMiltyAccept,
  runMiltyPrepare,
  type MiltyAcceptDeps,
} from "./miltyAccept";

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

function stubFetch(acceptStatus = 200, draftStatus = 200) {
  const calls: Call[] = [];
  const fetchMock = (
    path: string,
    init?: { method?: string; body?: string },
  ): Promise<Response> => {
    const body = init?.body ? (JSON.parse(init.body) as Record<string, unknown>) : undefined;
    calls.push({ method: init?.method ?? "GET", path: String(path), body });
    if (String(path).includes("/lobby/draft") && draftStatus !== 200) {
      return Promise.resolve(
        new Response(JSON.stringify({ detail: "draft refused by the server" }), {
          status: draftStatus,
        }),
      );
    }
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

describe("runMiltyPrepare (T-0599)", () => {
  it("opens unlisted with reset and PUTs the Milty draft before any generate", async () => {
    const calls = stubFetch();
    const { result } = renderDeps();
    const value = creatorValue(true);

    await runMiltyPrepare(result.current, value, "Host");

    expect(calls.map(describeCall)).toEqual(["open unlisted", "PUT draft"]);
    expect(calls[0]?.body).toMatchObject({ reset: true, listed: false, name: "Friday" });
    const putBody = calls[1]?.body?.draft as { miltySettings?: unknown; lobbyType?: string };
    expect(putBody.lobbyType).toBe("milty");
    expect(putBody.miltySettings).toEqual(value.miltySettings);
    expect(useSetupStore.getState().miltySettings).toEqual(value.miltySettings);
    expect(useSetupStore.getState().lobbyType).toBe("milty");
  });

  it("concurrent prepare calls (double click / StrictMode) run the sequence exactly once", async () => {
    const calls = stubFetch();
    const { result } = renderDeps(true);
    const value = creatorValue(true);

    await Promise.all([
      runMiltyPrepare(result.current, value, "Host"),
      runMiltyPrepare(result.current, value, "Host"),
    ]);

    expect(calls.map(describeCall)).toEqual(["open unlisted", "PUT draft"]);
  });

  it("a refused first PUT closes the lobby again, never lists it, and propagates", async () => {
    const calls = stubFetch(200, 422);
    const { result } = renderDeps();

    await expect(runMiltyPrepare(result.current, creatorValue(true), "Host")).rejects.toThrow(
      /draft refused/,
    );

    expect(calls.map(describeCall)).toEqual(["open unlisted", "PUT draft", "close"]);
    expect(calls.some((c) => c.body?.listed === true)).toBe(false);
  });
});

describe("discardPreparedMilty (T-0599 attempt 2)", () => {
  it("awaits an in-flight prepare, then closes — Back mid-prepare leaves no orphan lobby", async () => {
    const state = createMiltyPrepareState();
    let resolvePrepare!: () => void;
    const preparing = new Promise<void>((resolve) => {
      resolvePrepare = resolve;
    });
    state.preparing = preparing;
    // The StartScreen prepare wrapper's continuation (registered when the
    // prepare started, before any discard): marks the lobby opened.
    const wrapped = preparing.then(() => {
      state.opened = true;
    });
    const close = vi.fn(() => Promise.resolve(undefined));

    const discarding = discardPreparedMilty(close, state);
    expect(close).not.toHaveBeenCalled();

    resolvePrepare();
    await wrapped;
    await discarding;

    expect(close).toHaveBeenCalledTimes(1);
    expect(state.opened).toBe(false);
  });

  it("a failed prepare needs no close from discard (prepare already closed it)", async () => {
    const state = createMiltyPrepareState();
    state.preparing = Promise.reject(new Error("prepare refused"));
    const close = vi.fn(() => Promise.resolve(undefined));

    await discardPreparedMilty(close, state);

    expect(close).not.toHaveBeenCalled();
    expect(state.opened).toBe(false);
  });

  it("concurrent discards share one close; opened clears only after it succeeds", async () => {
    const state = createMiltyPrepareState();
    state.opened = true;
    let resolveClose!: (value: unknown) => void;
    const close = vi.fn(
      () => new Promise<unknown>((resolve) => { resolveClose = resolve; }),
    );

    const first = discardPreparedMilty(close, state);
    const second = discardPreparedMilty(close, state);

    expect(second).toBe(first);
    expect(close).toHaveBeenCalledTimes(1);
    expect(state.opened).toBe(true); // not cleared while the close is in flight

    resolveClose(undefined);
    await first;
    expect(state.opened).toBe(false);
  });

  it("a failed close keeps opened=true so a later discard retries it", async () => {
    const state = createMiltyPrepareState();
    state.opened = true;
    const close = vi
      .fn()
      .mockRejectedValueOnce(new Error("close refused"))
      .mockResolvedValue(undefined);

    await discardPreparedMilty(close, state);
    expect(state.opened).toBe(true);

    await discardPreparedMilty(close, state);
    expect(close).toHaveBeenCalledTimes(2);
    expect(state.opened).toBe(false);
  });
});
