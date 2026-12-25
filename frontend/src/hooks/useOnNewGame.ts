import { useEffect, useRef } from "react";

/**
 * Calls `reset` when the table shows another game (a new one, or a save loaded in place), for local state that
 * points at a player. Web-data has no game id, so the seats tell: a player or faction that was not there before.
 * A player who drops out (elimination) is no new game. Two saves with the same seats look like one game.
 */
export function useOnNewGame(
  players: readonly { discordId: string; faction: string }[],
  reset: () => void,
): void {
  const seen = useRef<string[]>([]);
  useEffect(() => {
    if (players.length === 0) return;
    const before = seen.current;
    seen.current = players.map((p) => `${p.discordId}:${p.faction}`);
    if (before.length > 0 && seen.current.some((seat) => !before.includes(seat))) reset();
  }, [players, reset]);
}
