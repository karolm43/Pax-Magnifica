import { useUser } from "@/api/auth/useUser";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useGameData } from "@/state/useGameContext";
import { getPlayerDisplayName } from "@/domains/game-shell/components/gameStatePlayers";
import type { PlayerData } from "@/entities/data/types";

/** A player who holds a real faction (not the neutral deck or an empty seat). */
function isSeated(player: PlayerData): boolean {
  if (!player.faction || player.faction === "neutral") return false;
  const name = getPlayerDisplayName(player, player.color).toLowerCase();
  return !name.endsWith(".deck") && !name.endsWith('.deck"');
}

/** The player this browser play as, from a plain list of seats. */
export function selectViewerSeat(
  players: PlayerData[],
  me: { network?: boolean | null; player_id?: string | null } | undefined,
  discordId: string | undefined,
): PlayerData | undefined {
  if (me?.network && me.player_id) {
    const mine = players.find((player) => player.discordId === me.player_id);
    if (mine) return mine;
  }

  if (discordId) {
    const mine = players.find((player) => player.discordId === discordId);
    if (mine) return mine;
  }

  return (
    players.find(
      (player) => player.controlType === "HUMAN" && isSeated(player),
    ) ?? players.find(isSeated)
  );
}

/**
 * The player whose desk, accent and board perspective this browser shows,
 * picked from the seats already loaded here.
 *
 * Priority:
 *   1. network game — the seat bound to this client's token (`/network/me`),
 *   2. local play — the Discord user's seat when signed in,
 *   3. local play without a login — the first human-controlled seat,
 *   4. the first seated player (so the board still has an orientation).
 *
 * Unlike `useDeskPlayer` it never follows the active turn: rotating the board
 * must not move every time the turn passes to another player.
 */
export function useViewerSeatFor(
  players: PlayerData[],
): PlayerData | undefined {
  const { data: me } = useNetworkMe();
  const { user } = useUser();
  return selectViewerSeat(players, me, user?.discord_id);
}

/** `useViewerSeatFor` against the built game context. */
export function useViewerSeat(): PlayerData | undefined {
  const gameData = useGameData();
  return useViewerSeatFor(gameData?.playerData ?? []);
}
