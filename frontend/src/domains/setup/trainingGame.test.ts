/**
 * The training game: what it sends to the server (T-0047 step 5). The same calls as the solo
 * wizard, in the same order, then the speaker, and fixed choices for a small table.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { usePlayerName } from "@/domains/network/playerName";
import { useTutorialStore } from "@/domains/tutorial/tutorialStore";
import { RANDOM_FACTION, useSetupStore } from "./useSetupStore";
import { hasRunningGame, startTrainingGame } from "./trainingGame";

type Call = { url: string; init?: RequestInit };

const calls: Call[] = [];

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function bodyOf(path: string): Record<string, unknown> {
  const call = calls.find((entry) => entry.url === `/bot${path}`);
  expect(call, `${path} was called`).toBeDefined();
  return parseBody(call);
}

function parseBody(call: Call | undefined): Record<string, unknown> {
  const body = call?.init?.body;
  return typeof body === "string"
    ? (JSON.parse(body) as Record<string, unknown>)
    : {};
}

function stubServer(overrides: Record<string, Response> = {}): void {
  vi.stubGlobal(
    "fetch",
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.toString()
            : input.url;
      calls.push({ url, init });
      if (overrides[url]) return overrides[url];
      if (url === "/bot/engine/config") {
        return json({ seats: ["111", "222", "333", "444", "555", "666"] });
      }
      return json({ ok: true, open: true });
    }),
  );
}

beforeEach(() => {
  calls.length = 0;
  useSetupStore.getState().reset();
  usePlayerName.setState({ name: "Tester" });
  useTutorialStore.setState({ seenTips: ["combat"], tipsDisabled: true });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("startTrainingGame", () => {
  it("sends a three-player table with fixed choices, in the wizard's order", async () => {
    stubServer();
    const navigate = vi.fn();

    await startTrainingGame({ navigate });

    expect(calls.map((call) => call.url)).toEqual([
      "/bot/engine/config",
      "/bot/lobby/open",
      "/bot/lobby/draft",
      "/bot/game/new",
      "/bot/lobby/seat",
      "/bot/speaker/set",
    ]);

    expect(bodyOf("/lobby/open")).toMatchObject({
      reset: true,
      listed: false,
      host_name: "Tester",
      name: "Training game",
    });

    const draft = bodyOf("/lobby/draft").draft as {
      slots: Record<string, unknown>[];
      owners: string[];
    };
    expect(draft.owners).toEqual(["host"]);
    expect(draft.slots).toHaveLength(3);
    expect(draft.slots[0]).toMatchObject({
      name: "Tester",
      factionId: "sol",
      controlType: "HUMAN",
      seat: 0,
    });
    expect(draft.slots.slice(1).map((slot) => slot.controlType)).toEqual(["BOT", "BOT"]);
    expect(draft.slots.slice(1).map((slot) => slot.factionId)).toEqual([
      RANDOM_FACTION,
      RANDOM_FACTION,
    ]);

    const request = parseBody(calls.find((c) => c.url === "/bot/game/new")) as {
      players: Record<string, unknown>[];
    };
    expect(request.players).toHaveLength(3);
    expect(request.players[0]).toMatchObject({
      faction_id: "sol",
      control_type: "HUMAN",
      name: "Tester",
      home_position: "111",
    });
    expect(request.players.slice(1).map((player) => player.control_type)).toEqual(["BOT", "BOT"]);
    expect(request.players.slice(1).map((player) => player.home_position)).toEqual(["222", "333"]);
    // The bots' factions stay a draw, and a bot has no fixed difficulty.
    expect(request.players[1].faction_id).toBeUndefined();
    expect(request.players[1].difficulty).toBeUndefined();

    expect(bodyOf("/speaker/set")).toEqual({ player_id: "p1" });
    expect(navigate).toHaveBeenCalledTimes(1);
  });

  it("turns the live guide on and counts every guide as unseen again", async () => {
    stubServer();

    await startTrainingGame({ navigate: vi.fn() });

    expect(useTutorialStore.getState().seenTips).toEqual([]);
    expect(useTutorialStore.getState().tipsDisabled).toBe(false);
    expect(JSON.parse(localStorage.getItem("tutorial:tips-seen") ?? "null")).toEqual([]);
    expect(localStorage.getItem("tutorial:tips-off")).toBe("0");
  });

  it("reports the server's message and leaves the seen guides alone", async () => {
    stubServer({
      "/bot/game/new": json({ detail: "Map string: unknown tiles" }, 422),
    });

    await expect(startTrainingGame({ navigate: vi.fn() })).rejects.toThrow(
      "Map string: unknown tiles",
    );
    expect(calls.some((call) => call.url === "/bot/speaker/set")).toBe(false);
    expect(useTutorialStore.getState().seenTips).toEqual(["combat"]);
  });
});

describe("hasRunningGame", () => {
  it("is true for whatever save is loaded right now, a solo game included", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        json({
          enabled: true,
          saves: [
            { name: "old", current: false },
            { name: "solo", current: true },
          ],
        }),
      ),
    );
    await expect(hasRunningGame()).resolves.toBe(true);
  });

  it("is false without a current save or with saves turned off", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => json({ enabled: true, saves: [{ name: "old", current: false }] })),
    );
    await expect(hasRunningGame()).resolves.toBe(false);

    vi.stubGlobal(
      "fetch",
      vi.fn(() => json({ enabled: false, saves: [] })),
    );
    await expect(hasRunningGame()).resolves.toBe(false);
  });
});
