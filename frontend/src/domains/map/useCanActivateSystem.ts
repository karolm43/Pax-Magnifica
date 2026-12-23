import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { useGameState } from "@/api/useGameState";
import { useGameData } from "@/state/useGameContext";
import { getTileById } from "@/entities/lookup/systems";
import type { PlayerData, PlayerDataResponse } from "@/entities/data/types";
import type { Tile } from "@/entities/game/types";

type GameState = PlayerDataResponse["gameState"];

/**
 * Does this turn still hold a tactical action for the player (RULES.md 31.7)? The action phase, their
 * turn, an action left, not passed and no tactical action under way. An open timing window only delays it.
 */
function hasActivationLeft(player: PlayerData, gameState: NonNullable<GameState>): boolean {
  if (gameState.phase !== "action") return false;
  const isTurnPlayer =
    gameState.activeTurnPlayer != null && player.color === gameState.activeTurnPlayer;
  if (!isTurnPlayer && player.active !== true) return false;
  // Puppets on a String: a passed player's extra action - still passed, yet acting.
  const hasPassed = player.passed === true && player.bonusAction !== true;
  // No field (old snapshots) = one action per turn.
  const hasActionLeft =
    player.actionsLeft != null ? player.actionsLeft > 0 : player.tookActionThisTurn !== true;
  return hasActionLeft && !hasPassed && (gameState.activeSystem ?? null) === null;
}

/** May this player start a tactical action now: one is left this turn and no timing window is open? */
export function canActivateNow(
  player: PlayerData | undefined,
  gameState: GameState | undefined,
): boolean {
  if (!player || !gameState) return false;
  return hasActivationLeft(player, gameState) && gameState.pendingWindow == null;
}

/** Does the system already hold this player's command token? */
export function hasOwnToken(
  tile: Pick<Tile, "commandCounters">,
  player: Pick<PlayerData, "faction" | "color">,
): boolean {
  return tile.commandCounters.some((c) => c === player.faction || c === player.color);
}

/**
 * A system the player may put a token on: not a hyperlane and without their own token, unless an
 * ability allows that (Il Na Viroset, RULES.md 62.23). A preview; the backend stays the judge.
 */
export function isActivationTarget(tile: Tile | undefined, player: PlayerData | undefined): boolean {
  if (!tile || !player || getTileById(tile.systemId)?.isHyperlane) return false;
  return player.canActivateOwnTokens === true || !hasOwnToken(tile, player);
}

export function useCanActivateSystem(player: PlayerData | undefined) {
  const params = useParams<{ mapid: string }>();
  const { data: gameState } = useGameState(params.mapid ?? DEFAULT_GAME_ID);
  const tiles = useGameData()?.tiles;
  return {
    canActivate: canActivateNow(player, gameState),
    /** The chance is gone, not just held up by a timing window or by data that is not there yet. */
    activationOver: !!player && !!gameState && !hasActivationLeft(player, gameState),
    isLegalSystem: (position: string) => isActivationTarget(tiles?.[position], player),
  };
}
