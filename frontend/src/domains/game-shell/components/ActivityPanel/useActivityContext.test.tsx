import { renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ActivityPlayer } from "@/api/useBoardEditor";
import { useActivityContext } from "./useActivityContext";

const net = vi.hoisted(() => ({
  tilePositions: ["101:33"] as string[] | undefined,
  gameData: {
    playerData: [{ discordId: "p1", displayName: "Sol" }],
    strategyCardIdMap: { 1: "leadership" },
  } as unknown,
}));

vi.mock("react-router-dom", () => ({ useParams: () => ({ mapid: "g1" }) }));
vi.mock("@/api/usePlayerData", () => ({ usePlayerData: () => ({ data: net.tilePositions }) }));
vi.mock("@/state/useGameContext", () => ({ useGameData: () => net.gameData }));

const person = (name: string): ActivityPlayer => ({
  faction: "sol",
  color: "red",
  display_name: name,
  is_bot: false,
});

describe("Activity context stays stable across a refetch (T-0926)", () => {
  it("returns the same object when tile positions, players and game data are equal", () => {
    const { result, rerender } = renderHook(
      ({ players }: { players: Record<string, ActivityPlayer> }) => useActivityContext(players),
      { initialProps: { players: { p1: person("Ala") } } },
    );
    const first = result.current;

    // A new feed entry brings fresh references but the same content.
    net.tilePositions = ["101:33"];
    net.gameData = {
      playerData: [{ discordId: "p1", displayName: "Sol" }],
      strategyCardIdMap: { 1: "leadership" },
    };
    rerender({ players: { p1: person("Ala") } });
    expect(result.current).toBe(first);

    // A changed faction name really is a new context.
    net.gameData = {
      playerData: [{ discordId: "p1", displayName: "Baron" }],
      strategyCardIdMap: { 1: "leadership" },
    };
    rerender({ players: { p1: person("Ala") } });
    expect(result.current).not.toBe(first);
    expect(result.current.players.p1.faction_name).toBe("Baron");
  });

  it("returns the cached context on the same references before building or stringifying", () => {
    const players = { p1: person("Ala") };
    const { result, rerender } = renderHook(() => useActivityContext(players));
    const first = result.current;
    const stringify = vi.spyOn(JSON, "stringify");
    try {
      rerender();
      expect(result.current).toBe(first);
      expect(stringify).not.toHaveBeenCalled();
    } finally {
      stringify.mockRestore();
    }
  });
});
