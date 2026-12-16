/*
 * Lobby room logic (T-0473): start blockers, guest seat editing, draw-two offers,
 * bot first-offer picks, the start request — plus the lobby chat hook it ships with.
 * Stores are seeded directly (`useSetupStore` / `useLobbyRole` are plain zustand), and
 * the network (`fetch`, the injected `onStart`) is stubbed: no server needed.
 */
import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  AVAILABLE_COLORS,
  RANDOM_FACTION,
  useSetupStore,
  type SetupSlot,
} from "../useSetupStore";
import { useLobbyRole } from "@/domains/network/setupSync";
import type { FactionInfo } from "@/api/useNewGame";
import {
  applyBotOfferPicks,
  computeStartBlockers,
  useLobbyRoom,
  type LobbyNewGameRequest,
} from "./useLobbyRoom";
import { formatSystemLine, useLobbyChat, type LobbyChatMessage } from "./useLobbyChat";

const faction = (id: string): FactionInfo =>
  ({
    id,
    name: id,
    starting_tech_amount: 0,
    starting_tech_options: [],
    preferred_colours: [],
  }) as unknown as FactionInfo;
const FACTIONS: FactionInfo[] = [faction("sol"), faction("hacan"), faction("winnu")];

function makeSlot(index: number, patch: Partial<SetupSlot> = {}): SetupSlot {
  return {
    name: "",
    color: AVAILABLE_COLORS[index % AVAILABLE_COLORS.length],
    seat: index,
    factionId: RANDOM_FACTION,
    controlType: "HUMAN",
    difficulty: null,
    personality: null,
    ...patch,
  };
}

function seedRoom(slots: SetupSlot[]) {
  useSetupStore.setState({ slots, playerCount: slots.length });
}

function seedGuest(mySlot = 1) {
  useLobbyRole.setState({
    active: true,
    isGuest: true,
    mySlot,
    owners: slots6Owners(),
    ownerNames: [null, "Anna", null, null, null, null],
    factionOffers: {},
  });
}

function slots6Owners(): (string | null)[] {
  return ["host", null, "m1", "m2", null, "m3"];
}

beforeEach(() => {
  useSetupStore.getState().reset();
  useLobbyRole.setState({
    active: false,
    isGuest: false,
    mySlot: null,
    owners: [],
    ownerNames: [],
    links: [],
    lobbyName: "",
    hostName: "",
    listed: true,
    pax: false,
    paxShardCopies: 3,
    factionOffers: {},
    factionPicked: {},
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("computeStartBlockers", () => {
  it("names the seats that need a player or a bot", () => {
    const slots = Array.from({ length: 6 }, (_, i) => makeSlot(i));
    const blockers = computeStartBlockers(slots, {
      active: true,
      owners: slots6Owners(),
      drawTwo: false,
    });
    expect(blockers).toContain("Seats 2 and 5 need a player or a bot");
  });

  it("a bot seat and an owned seat are never empty-seat blockers", () => {
    const slots = [makeSlot(0), makeSlot(1, { controlType: "BOT" })];
    const blockers = computeStartBlockers(slots, {
      active: true,
      owners: ["host", null],
      drawTwo: false,
    });
    expect(blockers).not.toContain("Seats 2 need a player or a bot");
  });

  it("draw two: a human who has not picked from their offers blocks the start", () => {
    const slots = [
      makeSlot(0, { name: "Anna" }),
      makeSlot(1, { factionId: "sol" }),
      makeSlot(2, { controlType: "BOT" }), // bot takes its first offer: no blocker
    ];
    const blockers = computeStartBlockers(slots, {
      active: false,
      owners: [],
      drawTwo: true,
      offers: { "0": ["sol", "hacan"], "1": ["sol", "winnu"], "2": ["hacan", "winnu"] },
    });
    expect(blockers).toContain("Anna has not picked a faction yet");
    expect(blockers).toHaveLength(1);
  });

  it("draw two under secret offers: the picked boolean names the unpicked seat (T-0511)", () => {
    // The host's projected view: only his own offers arrive ("0"), the other
    // seats are represented by the published picked booleans alone.
    const slots = [
      makeSlot(0, { name: "Hosty", factionId: "sol" }),
      makeSlot(1, { name: "Anna" }),
      makeSlot(2, { controlType: "BOT", factionId: "winnu" }),
    ];
    const blockers = computeStartBlockers(slots, {
      active: true,
      owners: ["host", "m1", null],
      ownerNames: ["Hosty", "Anna", null],
      drawTwo: true,
      offers: { "0": ["sol", "hacan"] },
      picked: { "0": true, "1": false, "2": true },
    });
    expect(blockers).toEqual(["Anna has not picked a faction yet"]);

    // Once every human seat reports picked, nothing blocks.
    const pickedSlots = [slots[0], makeSlot(1, { name: "Anna", factionId: "hacan" }), slots[2]];
    expect(
      computeStartBlockers(pickedSlots, {
        active: true,
        owners: ["host", "m1", null],
        ownerNames: ["Hosty", "Anna", null],
        drawTwo: true,
        offers: { "0": ["sol", "hacan"] },
        picked: { "0": true, "1": true, "2": true },
      }),
    ).toEqual([]);
  });

  it("two seats with the same colour block with their own message", () => {
    const slots = [makeSlot(0, { color: "red" }), makeSlot(1, { color: "red" })];
    expect(
      computeStartBlockers(slots, { active: false, owners: [], drawTwo: false }),
    ).toEqual(["Two seats use the same colour"]);
  });

  it("a tech-choosing faction never blocks the start (T-0595)", () => {
    const winnu = {
      ...faction("winnu"),
      starting_tech_amount: 1,
      starting_tech_options: ["amd", "gd"],
    } as FactionInfo;
    const slots = [makeSlot(0, { factionId: "winnu" })];
    expect(
      computeStartBlockers(slots, {
        active: false,
        owners: [],
        drawTwo: false,
        factionById: new Map([["winnu", winnu]]),
      }),
    ).toEqual([]);
  });

  it("a fixed speaker outside the seats blocks the start", () => {
    const blockers = computeStartBlockers([makeSlot(0)], {
      active: false,
      owners: [],
      drawTwo: false,
      speakerIndex: 3,
    });
    expect(blockers).toContain("The first speaker is not one of the seats");
  });

  it("milty: an unfinished draft blocks the start, a done one does not (T-0536)", () => {
    const slots = Array.from({ length: 6 }, (_, i) =>
      makeSlot(i, i === 0 ? {} : { controlType: "BOT" as const }),
    );
    const base = {
      active: true,
      owners: ["host", null, null, null, null, null],
      drawTwo: false,
      // Slots carry no draft picks: the draft decides factions/speaker, so
      // neither the duplicate-faction nor the speaker/validate checks apply.
      speakerIndex: 9,
      factionById: new Map(FACTIONS.map((f) => [f.id, f])),
      mapString: "",
    };
    expect(computeStartBlockers(slots, { ...base, miltyPhase: "picking" })).toContain(
      "The Milty draft is not complete yet",
    );
    expect(computeStartBlockers(slots, { ...base, miltyPhase: "waiting" })).toContain(
      "The Milty draft is not complete yet",
    );
    expect(computeStartBlockers(slots, { ...base, miltyPhase: "done" })).toEqual([]);
  });
});

describe("useLobbyRoom — guest editing", () => {
  it("a guest cannot edit another seat, but edits their own", () => {
    seedRoom([makeSlot(0, { name: "Hosty" }), makeSlot(1, { name: "Anna" })]);
    seedGuest(1);
    const { result } = renderHook(() => useLobbyRoom({ factions: FACTIONS }));

    let editedOther = true;
    act(() => {
      editedOther = result.current.pickFaction(0, "hacan");
    });
    expect(editedOther).toBe(false);
    expect(useSetupStore.getState().slots[0].factionId).toBe(RANDOM_FACTION);

    act(() => {
      expect(result.current.pickFaction(1, "hacan")).toBe(true);
    });
    expect(useSetupStore.getState().slots[1].factionId).toBe("hacan");
    expect(result.current.seats[1].canEdit).toBe(true);
    expect(result.current.seats[0].canEdit).toBe(false);
  });

  it("a guest cannot start the game (host-gated start)", async () => {
    seedRoom([makeSlot(0, { factionId: "sol" }), makeSlot(1, { factionId: "hacan" })]);
    seedGuest(1);
    // Both seats owned, no blockers: only the host gate can refuse the start.
    useLobbyRole.setState({ owners: ["host", "me"], ownerNames: ["Hosty", "Anna"] });
    const onStart = vi.fn(() => Promise.resolve());
    const { result } = renderHook(() => useLobbyRoom({ factions: FACTIONS, onStart }));
    expect(result.current.startBlockers).toEqual([]);
    let started = true;
    await act(async () => {
      started = await result.current.start();
    });
    expect(started).toBe(false);
    expect(onStart).not.toHaveBeenCalled();
  });

  it("a guest cannot change the host settings", () => {
    seedRoom([makeSlot(0), makeSlot(1)]);
    seedGuest(1);
    const { result } = renderHook(() => useLobbyRoom({ factions: FACTIONS }));
    act(() => {
      result.current.setVpsToWin(14);
      result.current.setUndoPolicy("off");
      result.current.setSpeakerIndex(0);
    });
    const state = useSetupStore.getState();
    expect(state.vpsToWin).toBe(10);
    expect(state.undoPolicy).toBe("everyone");
    expect(state.speakerIndex).toBeNull();
    expect(state.drawTwo).toBe(false);
    expect(result.current.canEditSettings).toBe(false);
  });

  it("guest seat edits ignore a legacy startingTech field (T-0595)", () => {
    seedRoom([makeSlot(0, { name: "Hosty" }), makeSlot(1, { name: "Anna" })]);
    seedGuest(1);
    const { result } = renderHook(() => useLobbyRoom({ factions: FACTIONS }));

    let updated = true;
    act(() => {
      updated = result.current.updateSeat(
        1,
        { startingTech: ["amd"] } as unknown as Partial<SetupSlot>,
      );
    });
    expect(updated).toBe(false);
    expect(useSetupStore.getState().slots[1]).not.toHaveProperty("startingTech");
  });

  it("draw two: a guest pick is limited to the offers dealt to their seat", () => {
    seedRoom([makeSlot(0), makeSlot(1)]);
    seedGuest(1);
    useSetupStore.getState().setDrawTwo(true);
    useLobbyRole.setState({ factionOffers: { "1": ["sol", "hacan"] } });
    const { result } = renderHook(() => useLobbyRoom({ factions: FACTIONS }));

    act(() => {
      expect(result.current.pickFaction(1, "winnu")).toBe(false);
    });
    expect(useSetupStore.getState().slots[1].factionId).toBe(RANDOM_FACTION);

    act(() => {
      expect(result.current.pickFaction(1, "sol")).toBe(true);
    });
    expect(useSetupStore.getState().slots[1].factionId).toBe("sol");
  });

  it("host room: projected offers + picked booleans block the start until the guest picks (T-0511)", () => {
    seedRoom([
      makeSlot(0, { name: "Hosty", factionId: "sol" }),
      makeSlot(1, { name: "Anna" }),
      makeSlot(2, { controlType: "BOT", factionId: "winnu" }),
    ]);
    useSetupStore.getState().setDrawTwo(true);
    useLobbyRole.setState({
      active: true,
      isGuest: false,
      mySlot: 0,
      owners: ["host", "m1", null],
      ownerNames: ["Hosty", "Anna", null],
      factionOffers: { "0": ["sol", "hacan"] },
      factionPicked: { "0": true, "1": false, "2": true },
    });
    const { result } = renderHook(() => useLobbyRoom({ factions: FACTIONS }));

    expect(result.current.startBlockers).toContain("Anna has not picked a faction yet");
    expect(result.current.canStart).toBe(false);
    expect(result.current.startBlockers.some((b) => b.includes("Player 3"))).toBe(false);
  });
});

describe("useLobbyRoom — bots and the deal", () => {
  it("a bot seat takes its first offer (pure helper and hook effect)", async () => {
    const slots = [
      makeSlot(0, { controlType: "BOT" }),
      makeSlot(1),
      makeSlot(2, { controlType: "BOT", factionId: "winnu" }),
    ];
    const offers = { "0": ["sol", "hacan"], "2": ["sol", "hacan"] };
    const next = applyBotOfferPicks(slots, offers, true);
    expect(next[0].factionId).toBe("sol");
    expect(next[1].factionId).toBe(RANDOM_FACTION); // humans untouched
    expect(next[2].factionId).toBe("sol"); // not offered -> first offer

    seedRoom(slots);
    useSetupStore.getState().setDrawTwo(true);
    useLobbyRole.setState({ factionOffers: offers });
    renderHook(() => useLobbyRoom({ factions: FACTIONS }));
    await waitFor(() => expect(useSetupStore.getState().slots[0].factionId).toBe("sol"));
  });

  it("deal() posts to the server deal and stores the returned offers", async () => {
    seedRoom([makeSlot(0), makeSlot(1)]);
    const fetchMock = vi.fn(() =>
      Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve({
            draft: { factionOffers: { "0": ["sol", "hacan"], "1": ["winnu", "sol"] } },
          }),
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const { result } = renderHook(() => useLobbyRoom({ factions: FACTIONS }));

    let dealt = false;
    await act(async () => {
      dealt = await result.current.deal();
    });
    expect(dealt).toBe(true);
    expect(fetchMock).toHaveBeenCalledWith(
      "/bot/lobby/deal-factions",
      expect.objectContaining({ method: "POST" }),
    );
    expect(useLobbyRole.getState().factionOffers).toEqual({
      "0": ["sol", "hacan"],
      "1": ["winnu", "sol"],
    });
  });
});

describe("useLobbyRoom — start", () => {
  it("the request body carries VP, speaker, undo policy and clock exactly as chosen", async () => {
    seedRoom([makeSlot(0, { factionId: "sol" }), makeSlot(1, { factionId: "hacan" })]);
    const store = useSetupStore.getState();
    store.setVpsToWin(12);
    store.setSpeakerIndex(1);
    store.setUndoPolicy("host");
    store.setClock({ preset: "custom", customMinutes: 90, customIncrementSeconds: 45 });

    let captured: LobbyNewGameRequest | null = null;
    const { result } = renderHook(() =>
      useLobbyRoom({
        factions: FACTIONS,
        onStart: (request) => {
          captured = request;
          return Promise.resolve();
        },
      }),
    );
    expect(result.current.canStart).toBe(true);
    expect(result.current.startBlockers).toEqual([]);

    let started = false;
    await act(async () => {
      started = await result.current.start();
    });
    expect(started).toBe(true);
    expect(captured).not.toBeNull();
    const request = captured as unknown as LobbyNewGameRequest;
    expect(request.vps_to_win).toBe(12);
    expect(request.speaker_index).toBe(1);
    expect(request.undo_policy).toBe("host");
    expect(request.chess_clock).toEqual({ total_minutes: 90, increment_seconds: 45 });
  });

  it("start() refuses while blockers remain and never calls onStart", async () => {
    seedRoom([makeSlot(0, { color: "red" }), makeSlot(1, { color: "red" })]);
    const onStart = vi.fn(() => Promise.resolve());
    const { result } = renderHook(() => useLobbyRoom({ factions: FACTIONS, onStart }));
    expect(result.current.canStart).toBe(false);
    let started = true;
    await act(async () => {
      started = await result.current.start();
    });
    expect(started).toBe(false);
    expect(onStart).not.toHaveBeenCalled();
  });

  it("a second start while the first is in flight posts nothing, and success stays locked", async () => {
    seedRoom([makeSlot(0, { factionId: "sol" }), makeSlot(1, { factionId: "hacan" })]);
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    const onStart = vi.fn(() => gate);
    const { result } = renderHook(() => useLobbyRoom({ factions: FACTIONS, onStart }));

    let first: Promise<boolean> = Promise.resolve(false);
    let second: Promise<boolean> | null = null;
    act(() => {
      first = result.current.start();
      second = result.current.start(); // same tick, before any re-render
    });
    expect(onStart).toHaveBeenCalledTimes(1);
    await act(async () => {
      expect(await second).toBe(false);
    });
    act(() => release());
    await act(async () => {
      expect(await first).toBe(true);
    });
    // Locked until the intro/game takes over: still submitting, still refused.
    expect(result.current.submitting).toBe(true);
    let again = true;
    await act(async () => {
      again = await result.current.start();
    });
    expect(again).toBe(false);
    expect(onStart).toHaveBeenCalledTimes(1);
  });

  it("a failed start unlocks for a retry", async () => {
    seedRoom([makeSlot(0, { factionId: "sol" }), makeSlot(1, { factionId: "hacan" })]);
    const onStart = vi
      .fn()
      .mockRejectedValueOnce(new Error("boom"))
      .mockResolvedValue(undefined);
    const { result } = renderHook(() => useLobbyRoom({ factions: FACTIONS, onStart }));

    let first = true;
    let second = false;
    await act(async () => {
      first = await result.current.start();
    });
    expect(first).toBe(false);
    expect(result.current.submitting).toBe(false);
    await act(async () => {
      second = await result.current.start();
    });
    expect(second).toBe(true);
    expect(onStart).toHaveBeenCalledTimes(2);
  });

  it("shrinking the seats resets a fixed speaker that falls outside (hook clamp)", async () => {
    seedRoom([makeSlot(0), makeSlot(1), makeSlot(2), makeSlot(3)]);
    useSetupStore.getState().setSpeakerIndex(3);
    const { result } = renderHook(() => useLobbyRoom({ factions: FACTIONS }));
    expect(result.current.settings.speakerIndex).toBe(3);

    act(() => {
      // No room setter any more (T-0533): the count is fixed at open; a store
      // resize (local/creator path) still triggers the hook's speaker clamp.
      useSetupStore.getState().setPlayerCount(2);
    });
    await waitFor(() => expect(useSetupStore.getState().speakerIndex).toBeNull());
    expect(useSetupStore.getState().playerCount).toBe(2);
  });
});

describe("useLobbyChat", () => {
  const message = (seq: number, patch: Partial<LobbyChatMessage> = {}): LobbyChatMessage => ({
    seq,
    kind: "chat",
    sender: "Anna",
    text: `line ${seq}`,
    code: null,
    params: {},
    at: seq,
    ...patch,
  });

  it("polls after the last seq when chat_seq grows, and resets when it drops", async () => {
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        calls.push(url);
        if (url.endsWith("after=1")) {
          return Promise.resolve({
            ok: true,
            json: () => Promise.resolve({ messages: [message(6)] }),
          });
        }
        if (url.endsWith("after=0")) {
          return Promise.resolve({
            ok: true,
            json: () => Promise.resolve({ messages: [message(1)] }),
          });
        }
        return Promise.resolve({
          ok: true,
          json: () => Promise.resolve({ messages: [] }),
        });
      }),
    );
    const { result, rerender } = renderHook(
      (p: { chatSeq: number }) => useLobbyChat({ chatSeq: p.chatSeq }),
      { initialProps: { chatSeq: 0 } },
    );
    rerender({ chatSeq: 5 });
    await waitFor(() => expect(result.current.messages.map((m) => m.seq)).toEqual([1]));
    // ^ after=0 answered seq 1 first; the next growth polls after=1.
    rerender({ chatSeq: 6 });
    await waitFor(() => expect(result.current.messages.map((m) => m.seq)).toEqual([1, 6]));

    // chat_seq drops (store swap): the list resets and refetches from 0.
    rerender({ chatSeq: 1 });
    await waitFor(() => expect(result.current.messages.map((m) => m.seq)).toEqual([1]));
    expect(calls[calls.length - 1]).toContain("after=0");
  });

  it("send() trims, posts, and merges the returned log", async () => {
    const fetchMock = vi.fn((url: string, init?: RequestInit) => {
      void url;
      return Promise.resolve({
        ok: true,
        json: () =>
          Promise.resolve({
            messages: [
              message(1, {
                text: (JSON.parse(init?.body as string) as { text: string }).text,
              }),
            ],
          }),
      });
    });
    vi.stubGlobal("fetch", fetchMock);
    const { result } = renderHook(() => useLobbyChat({ chatSeq: 0 }));

    let sent = false;
    await act(async () => {
      sent = await result.current.send("  hello lobby  ");
    });
    expect(sent).toBe(true);
    expect(JSON.parse(fetchMock.mock.calls[0][1]?.body as string)).toEqual({
      text: "hello lobby",
    });
    expect(result.current.lines).toEqual([
      { seq: 1, kind: "chat", sender: "Anna", display: "hello lobby" },
    ]);

    await act(async () => {
      expect(await result.current.send("   ")).toBe(false);
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("formats system codes into English lines (aliases included)", () => {
    expect(formatSystemLine("member_joined", { name: "Anna" })).toBe("Anna joined");
    expect(formatSystemLine("map_changed", { mapString: "random" })).toBe(
      "The host set the map to Random map",
    );
    expect(formatSystemLine("vps_changed", { vpsToWin: 12 })).toBe(
      "The host set the game to 12 victory points",
    );
    expect(formatSystemLine("vps_changed", { vps: 14 })).toBe(
      "The host set the game to 14 victory points",
    );
    expect(formatSystemLine("speaker_changed", { speakerIndex: 2 })).toBe(
      "The host set Player 3 as the first speaker",
    );
    expect(formatSystemLine("speaker_changed", { speaker: null })).toBe(
      "The host left the first speaker random",
    );
    expect(formatSystemLine("undo_policy_changed", { undoPolicy: "host" })).toBe(
      "The host set undo to Host only",
    );
    expect(formatSystemLine("clock_preset_changed", { clockPreset: "blitz" })).toBe(
      "The host set the time limit to Blitz",
    );
    expect(formatSystemLine("draw_two_changed", { drawTwo: true })).toBe(
      "The host turned on draw two, pick one",
    );
    expect(formatSystemLine("factions_dealt", {})).toBe("Factions were dealt");
    expect(formatSystemLine("something_new", {})).toBeNull();
  });
});
