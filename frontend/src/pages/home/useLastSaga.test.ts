/* T-0478: the "Your saga" hook — newest playable save, Chronicle chapter + ranked moments,
 * "you" from the local profile (else the leader), the loading/empty/ready status, the guarded
 * load path (`loading`/`loadError`, no double-load), and stable memoisation. */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import { createElement, type ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ActivityEntry, ActivityFact } from "@/api/useBoardEditor";
import { usePlayerName } from "@/domains/network/playerName";
import { saveStoryQuery } from "@/domains/network/LobbyScreens.story";
import { useLastSaga } from "./useLastSaga";

type SaveInfo = {
  name: string;
  modified: number;
  round_number: number | null;
  phase: string | null;
  players: string[];
  broken: boolean;
  current: boolean;
};

const fact = (f: Partial<ActivityFact> & { type: string }): ActivityFact => ({
  player_id: null,
  value: null,
  detail: null,
  delta: null,
  ...f,
});

function entry(seq: number, round: number, facts: ActivityFact[], actorId: string | null = "p1"): ActivityEntry {
  return {
    seq,
    is_current: seq === 5,
    created_at: null,
    activity: {
      kind: "tactical",
      action: "component.use",
      actor_id: actorId,
      target_id: null,
      subject: null,
      detail: null,
      round,
      phase: "action",
      facts,
    },
  };
}

const PLAYERS = [
  { id: "p1", name: "Ann", faction_id: "sol", color: "blue", victory_points: 4, is_bot: false },
  { id: "p2", name: "Bob", faction_id: "hacan", color: "red", victory_points: 7, is_bot: false },
  { id: "p3", name: "Botty", faction_id: "letnev", color: "green", victory_points: 7, is_bot: true },
];

/** Story moments: breakthrough (seq 1) < Mecatol taken (seq 2) < hero played (seq 3), plus a
 * low-drama wormhole (seq 4, the newest) and an undone hero on the redo branch (seq 9). */
const ENTRIES: ActivityEntry[] = [
  entry(1, 1, [fact({ type: "breakthrough_unlocked", player_id: "p2", value: "hacanbt" })], "p2"),
  entry(
    2,
    1,
    [
      fact({ type: "custodians_removed" }),
      fact({ type: "vp", player_id: "p1", delta: 1 }),
      fact({ type: "vp", player_id: "p2", delta: 2 }),
    ],
    "p1",
  ),
  entry(3, 2, [fact({ type: "leader", player_id: "p1", value: "solhero", detail: "purged" })], "p1"),
  entry(
    4,
    2,
    [fact({ type: "faction_token", player_id: "p2", value: "creussalpha", detail: "space", position: "205" })],
    "p2",
  ),
  entry(9, 2, [fact({ type: "leader", player_id: "p1", value: "letnevhero", detail: "purged" })], "p1"),
];

function storyWire(name: string, overrides: Record<string, unknown> = {}) {
  return {
    name,
    broken: false,
    round_number: 3,
    phase: "action",
    vps_to_win: 10,
    players: PLAYERS,
    activity: {
      current_seq: 5,
      entries: ENTRIES,
      players: {
        p1: { faction: "sol", color: "blue", display_name: "Ann", is_bot: false },
        p2: { faction: "hacan", color: "red", display_name: "Bob", is_bot: false },
        p3: { faction: "letnev", color: "green", display_name: "Botty", is_bot: true },
      },
    },
    ...overrides,
  };
}

const save = (name: string, modified: number, broken = false): SaveInfo => ({
  name,
  modified,
  round_number: 3,
  phase: "action",
  players: broken ? [] : ["Ann", "Bob"],
  broken,
  current: false,
});

type StoryReply = { status: number; body: unknown };

const state = {
  savesStatus: 200,
  savesBody: { enabled: true, saves: [] as SaveInfo[] },
  stories: new Map<string, StoryReply>(),
  loadStatus: 200,
  loadBody: { detail: "boom" } as unknown,
  loadGate: null as Promise<void> | null,
};

const fetchMock = vi.fn((input: unknown, init?: { method?: string }) => {
  const url = String(input);
  const reply = (status: number, body: unknown) =>
    ({
      ok: status >= 200 && status < 300,
      status,
      json: () => Promise.resolve(body),
      text: () => Promise.resolve(JSON.stringify(body)),
    }) as Response;
  void init;
  if (url === "/bot/saves/load") {
    const body = state.loadStatus >= 400 ? state.loadBody : state.savesBody;
    return state.loadGate
      ? state.loadGate.then(() => reply(state.loadStatus, body))
      : Promise.resolve(reply(state.loadStatus, body));
  }
  if (url === "/bot/saves") return Promise.resolve(reply(state.savesStatus, state.savesBody));
  const match = url.match(/^\/bot\/saves\/(.+)\/story$/);
  if (match) {
    const found = state.stories.get(decodeURIComponent(match[1]));
    return Promise.resolve(
      found ? reply(found.status, found.body) : reply(404, { detail: "Save not found" }),
    );
  }
  return Promise.resolve(reply(404, { detail: `Unexpected ${url}` }));
});

const fetchedUrls = () => fetchMock.mock.calls.map((c) => String(c[0]));
const loadPosts = () => fetchedUrls().filter((u) => u === "/bot/saves/load").length;

function renderSaga(options?: { enabled?: boolean }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) =>
    createElement(
      QueryClientProvider,
      { client },
      createElement(MemoryRouter, null, children),
    );
  return { ...renderHook(() => useLastSaga(options), { wrapper }), client };
}

/** One playable save whose story is `storyWire(name)`; renders and waits for `ready`. */
async function renderReady(name = "game-new.db") {
  state.savesBody = { enabled: true, saves: [save(name, 200)] };
  state.stories.set(name, { status: 200, body: storyWire(name) });
  const rendered = renderSaga();
  await waitFor(() => expect(rendered.result.current.status).toBe("ready"));
  return rendered;
}

beforeEach(() => {
  vi.clearAllMocks();
  state.savesStatus = 200;
  state.savesBody = { enabled: true, saves: [] };
  state.stories = new Map();
  state.loadStatus = 200;
  state.loadBody = { detail: "boom" };
  state.loadGate = null;
  usePlayerName.setState({ name: "" });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  usePlayerName.setState({ name: "" });
  vi.unstubAllGlobals();
});

describe("useLastSaga", () => {
  it("reuses the saga preview for the load list until the file changes", async () => {
    const { client } = await renderReady();
    const stories = () => fetchedUrls().filter((url) => url.endsWith("/story"));
    await client.fetchQuery(saveStoryQuery(save("game-new.db", 200)));
    expect(stories()).toEqual(["/bot/saves/game-new.db/story"]);
    await client.fetchQuery(saveStoryQuery(save("game-new.db", 201)));
    expect(stories()).toHaveLength(2);
  });

  it("picks the newest non-broken save and builds the saga from its story", async () => {
    usePlayerName.setState({ name: "ANN" }); // case-insensitive profile match
    state.savesBody = {
      enabled: true,
      // Deliberately unsorted, with the newest file broken.
      saves: [save("game-old.db", 100), save("game-broken.db", 300, true), save("game-new.db", 200)],
    };
    state.stories.set("game-new.db", { status: 200, body: storyWire("game-new.db") });
    state.stories.set("game-old.db", { status: 200, body: storyWire("game-old.db") });

    const { result } = renderSaga();
    await waitFor(() => expect(result.current.status).toBe("ready"));
    const saga = result.current.saga!;

    expect(saga.saveName).toBe("game-new.db");
    expect(saga.round).toBe(3);
    expect(saga.phase).toBe("action");
    expect(saga.vpsToWin).toBe(10);
    // "You" is Ann (the profile), even though Bob leads the standings.
    expect(saga.you).toMatchObject({ id: "p1", name: "Ann", factionId: "sol" });
    expect(saga.standings.map((p) => p.id)).toEqual(["p2", "p3", "p1"]);
    // Chronicle: the last chapter is the hero's round, with a real opener quote.
    expect(saga.chapterTitle).toBe("Round 2");
    expect(saga.opener?.text.length).toBeGreaterThan(0);
    expect(saga.opener?.author.length).toBeGreaterThan(0);
    // The broken file is never even asked for its story.
    expect(fetchedUrls()).not.toContain("/bot/saves/game-broken.db/story");
    expect(fetchedUrls()).not.toContain("/bot/saves/game-old.db/story");
  });

  it("skips saves the list already rules out (no players / round 0) without fetching their stories", async () => {
    state.savesBody = {
      enabled: true,
      saves: [
        { ...save("game-fresh.db", 300), round_number: 0 },
        { ...save("game-empty.db", 250), players: [] },
        save("game-old.db", 100),
      ],
    };
    state.stories.set("game-fresh.db", { status: 200, body: storyWire("game-fresh.db") });
    state.stories.set("game-empty.db", { status: 200, body: storyWire("game-empty.db") });
    state.stories.set("game-old.db", { status: 200, body: storyWire("game-old.db") });

    const { result } = renderSaga();
    await waitFor(() => expect(result.current.status).toBe("ready"));
    expect(result.current.saga!.saveName).toBe("game-old.db");
    expect(fetchedUrls()).not.toContain("/bot/saves/game-fresh.db/story");
    expect(fetchedUrls()).not.toContain("/bot/saves/game-empty.db/story");
  });

  it("ranks the key moments by drama (max 3), ignoring the undone branch", async () => {
    const { result } = await renderReady();

    const moments = result.current.saga!.moments;
    expect(moments.map((m) => m.kind)).toEqual(["hero", "custodians", "breakthrough"]);
    expect(moments[0]).toMatchObject({ kind: "hero", seq: 3, player: "p1", leaderId: "solhero" });
    // The newest moment (the wormhole, seq 4) is the least dramatic and drops out;
    // the undone hero (seq 9 > current_seq 5) never appears at all.
    expect(moments.map((m) => m.seq)).not.toContain(4);
    expect(moments.map((m) => m.seq)).not.toContain(9);
  });

  it("falls back to the leader when the profile name matches nobody", async () => {
    usePlayerName.setState({ name: "Somebody Else" });
    const { result } = await renderReady();
    expect(result.current.saga!.you).toMatchObject({ id: "p2", name: "Bob" });
  });

  it("is 'loading' while the saga is in flight, never flashing 'empty' first", async () => {
    state.savesBody = { enabled: true, saves: [save("game-new.db", 200)] };
    state.stories.set("game-new.db", { status: 200, body: storyWire("game-new.db") });
    const { result } = renderSaga();
    // First render: nothing has settled yet — loading, not the empty invitation.
    expect(result.current.status).toBe("loading");
    expect(result.current.saga).toBeNull();
    await waitFor(() => expect(result.current.status).toBe("ready"));

    // And a settled no-saves server transitions loading -> empty, not the other way round.
    state.savesBody = { enabled: true, saves: [] };
    const empty = renderSaga();
    expect(empty.result.current.status).toBe("loading");
    await waitFor(() => expect(empty.result.current.status).toBe("empty"));
    expect(empty.result.current.saga).toBeNull();
  });

  it("load() goes through the existing load path, mirrored on the saga", async () => {
    const { result } = await renderReady();
    expect(result.current.saga!.load).toBe(result.current.load);
    expect(result.current.loading).toBeNull();
    expect(result.current.loadError).toBeNull();

    await act(async () => {
      result.current.load();
      await Promise.resolve();
    });
    const loadCall = fetchMock.mock.calls.find((c) => String(c[0]) === "/bot/saves/load");
    expect(loadCall).toBeDefined();
    expect(JSON.parse(String((loadCall![1] as { body?: string }).body))).toEqual({ name: "game-new.db" });
  });

  it("ignores load() while a load is in flight (no double-click double-load)", async () => {
    const { result } = await renderReady();
    let release!: () => void;
    state.loadGate = new Promise<void>((resolve) => {
      release = resolve;
    });

    await act(async () => {
      result.current.load();
      result.current.load(); // same tick, before `loading` has even re-rendered
      await Promise.resolve();
    });
    await waitFor(() => expect(result.current.loading).toBe("game-new.db"));
    expect(loadPosts()).toBe(1);

    // Later clicks are ignored too, while the POST is still gated.
    await act(async () => {
      result.current.load();
      await Promise.resolve();
    });
    expect(loadPosts()).toBe(1);

    release();
    await waitFor(() => expect(result.current.loading).toBeNull());
    expect(loadPosts()).toBe(1);
  });

  it("surfaces loadError from a failed POST /saves/load and allows a retry", async () => {
    const { result } = await renderReady();
    state.loadStatus = 500;

    await act(async () => {
      result.current.load();
      await Promise.resolve();
    });
    await waitFor(() => expect(result.current.loadError).toContain("boom"));
    expect(result.current.loading).toBeNull();
    expect(loadPosts()).toBe(1);

    // The guard reset after the failure: a retry really POSTs again.
    state.loadStatus = 200;
    await act(async () => {
      result.current.load();
      await Promise.resolve();
    });
    await waitFor(() => expect(loadPosts()).toBe(2));
  });

  it("memoises: stable result and load across rerenders; profile change does not rebuild the Chronicle", async () => {
    const { result, rerender } = await renderReady();
    const first = result.current;
    const saga1 = first.saga!;

    rerender();
    expect(result.current).toBe(first);
    expect(result.current.saga!.load).toBe(saga1.load);

    await act(async () => {
      usePlayerName.setState({ name: "Bob" });
      await Promise.resolve();
    });
    // "You" re-picks, but the story-derived fields keep their identity (no Chronicle rebuild).
    expect(result.current.saga!.you).toMatchObject({ id: "p2", name: "Bob" });
    expect(result.current.saga!.moments).toBe(saga1.moments);
    expect(result.current.saga!.opener).toBe(saga1.opener);
    expect(result.current.saga!.standings).toBe(saga1.standings);
  });

  it("is empty when there are no saves", async () => {
    state.savesBody = { enabled: true, saves: [] };
    const { result } = renderSaga();
    await waitFor(() => expect(result.current.status).toBe("empty"));
    expect(result.current.saga).toBeNull();
    expect(fetchedUrls().some((u) => u.endsWith("/story"))).toBe(false);
  });

  it("is empty when saves are disabled on this server", async () => {
    state.savesBody = { enabled: false, saves: [save("game-new.db", 200)] };
    state.stories.set("game-new.db", { status: 200, body: storyWire("game-new.db") });
    const { result } = renderSaga();
    await waitFor(() => expect(result.current.status).toBe("empty"));
    expect(fetchedUrls()).not.toContain("/bot/saves/game-new.db/story");
  });

  it("is empty for a broken save, and falls through a broken story to an older save", async () => {
    // Only a broken save: no story is even fetched.
    state.savesBody = { enabled: true, saves: [save("game-broken.db", 300, true)] };
    const only = renderSaga();
    await waitFor(() => expect(only.result.current.status).toBe("empty"));
    expect(fetchedUrls()).not.toContain("/bot/saves/game-broken.db/story");
    only.unmount();

    // Newest readable file whose story reports broken: the older save's saga wins.
    state.savesBody = {
      enabled: true,
      saves: [save("game-old.db", 100), save("game-new.db", 200)],
    };
    state.stories.set("game-new.db", {
      status: 200,
      body: storyWire("game-new.db", { broken: true, players: [] }),
    });
    state.stories.set("game-old.db", { status: 200, body: storyWire("game-old.db") });
    const fallen = renderSaga();
    await waitFor(() => expect(fallen.result.current.status).toBe("ready"));
    expect(fallen.result.current.saga!.saveName).toBe("game-old.db");
  });

  it("is empty for a guest (enabled: false) without touching the saves routes", () => {
    const { result } = renderSaga({ enabled: false });
    expect(result.current.status).toBe("empty");
    expect(result.current.saga).toBeNull();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("is empty (never throws) when /saves answers 403 for a guest", async () => {
    state.savesStatus = 403;
    state.savesBody = { enabled: false, saves: [] };
    const { result } = renderSaga();
    await waitFor(() => expect(result.current.status).toBe("empty"));
    expect(result.current.saga).toBeNull();
  });
});
