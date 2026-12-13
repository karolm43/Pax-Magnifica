import type { GameState } from "@/entities/data/types";

/** Why the game ended (`gameState.endReason`), shared by every game-over line. */
export type EndReason = NonNullable<GameState["endReason"]>;

export type EndReasonOptions = {
  vpsToWin?: number;
  round?: number;
  maxRounds?: number | null;
};

/**
 * One sentence naming why the game ended. Without the round/VP numbers the
 * round-limit and victory-points wordings fall back to a generic sentence,
 * so callers that only know the reason (the coach hint) still name it.
 */
export function endReasonText(
  endReason: EndReason | null | undefined,
  opts: EndReasonOptions = {},
): string {
  switch (endReason) {
    case "round_limit": {
      const limit = opts.maxRounds ?? opts.round;
      return limit
        ? `Round ${limit} has ended. The highest score takes the throne.`
        : "The round limit was reached. The highest score takes the throne.";
    }
    case "no_objectives":
      return "No public objectives remain. The highest score takes the throne.";
    case "victory_points":
      return opts.vpsToWin && opts.round
        ? `Reached ${opts.vpsToWin} victory points in round ${opts.round}.`
        : "Someone reached the victory point goal.";
    default:
      // Unknown/absent reason: never claim a VP win we do not know happened.
      return "The game has ended.";
  }
}

/** Victory-screen wording (one sentence under the "Victory" heading). */
export function reasonText(
  gameState: Pick<GameState, "endReason" | "maxRounds">,
  vpsToWin: number,
  round: number,
): string {
  return endReasonText(gameState.endReason, {
    vpsToWin,
    round,
    maxRounds: gameState.maxRounds,
  });
}
