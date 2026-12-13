import type { PlayerData } from "@/entities/data/types";
import { useUser } from "@/api/auth/useUser";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { useGameData } from "@/state/useGameContext";

/**
 * Whether the current user can view secret-hand data, plus the user's ids.
 *
 * Offline / local play (`/network/me` says `network: false`) has no Discord login: the operator
 * sits at the table and sees the desk player's hand, so the hand entry points (toolbar button,
 * mobile sheet) must not hide behind the legacy Discord gate. `isLocalPlay` tells the hand
 * query to use a plain fetch there, since `authenticatedFetch` throws without a token.
 */
export function useSecretHandAccess(playerDataOverride?: PlayerData[] | null) {
  const { user } = useUser();
  const { data: networkMe } = useNetworkMe();
  const gameData = useGameData();
  const playerData = playerDataOverride ?? gameData?.playerData;

  const userId = user?.id ?? null;
  const userDiscordId = user?.discord_id ?? null;
  const isUserAuthenticated = Boolean(user?.authenticated && user?.token);
  const isInGame = Boolean(
    playerData?.some((player) => player.discordId === userDiscordId),
  );
  const isLocalPlay = networkMe?.network === false;
  // A spectator (T-0475) never sees a secret hand, not even the desk player's.
  const canViewSecretHand = !networkMe?.spectator && ((isUserAuthenticated && isInGame) || isLocalPlay);

  return { userId, userDiscordId, canViewSecretHand, isLocalPlay };
}
