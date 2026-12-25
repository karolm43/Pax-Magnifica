import type { PlayerData } from "@/entities/data/types";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { useGameData } from "@/state/useGameContext";

const nameOf = (player: PlayerData) => getPlayerFactionDisplayName(player)?.trim() || player.displayName;

/** A plain sentence (`windowStory`) with every player in it shown as in Activity: emblem and name in their colour. */
export function PlayerNames({ text }: { text: string }) {
  const players = (useGameData()?.playerData ?? []).filter((player) => player.faction && nameOf(player));
  const parts: (string | PlayerData)[] = [text];
  for (const player of players) {
    for (let i = parts.length - 1; i >= 0; i -= 1) {
      const part = parts[i];
      if (typeof part !== "string") continue;
      const pieces = part.split(nameOf(player));
      parts.splice(i, 1, ...pieces.flatMap((piece, n) => (n === 0 ? [piece] : [player, piece])));
    }
  }
  return (
    <>
      {parts.map((part, i) => (typeof part === "string" ? part : <PlayerTag key={i} playerId={part.discordId} size={14} known={{ name: nameOf(part) }} />))}
    </>
  );
}
