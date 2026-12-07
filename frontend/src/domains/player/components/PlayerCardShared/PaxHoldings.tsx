import type { PlayerData } from "@/entities/data/types";
import { getTableName } from "@/entities/game/playerUtils";
import { PromissoryNote } from "@/domains/player/components/PromissoryNote";
import { Relic } from "@/domains/player/components/Relic";
import styles from "./PaxHoldings.module.css";

/*
 * PAX holdings the ordinary rack cannot place: a relic lying next to the board (Luxarch Treatise)
 * and Support for the Throne control tokens. Both are public, both belong to the player whose
 * panel this is; render nothing in an official game.
 */

function tokenHolders(tokens: string[]): { id: string; count: number }[] {
  const counts = new Map<string, number>();
  for (const id of tokens) counts.set(id, (counts.get(id) ?? 0) + 1);
  return [...counts].map(([id, count]) => ({ id, count }));
}

export function PaxHoldings({
  player,
  players,
}: {
  player: PlayerData;
  players: PlayerData[];
}) {
  const byId = new Map(players.map((p) => [p.discordId, p]));
  const nameOf = (id: string) => {
    const seat = byId.get(id);
    return seat ? getTableName(seat) : id;
  };
  const placed = player.placedRelics ?? [];
  const notesInPlay = player.promissoryNotesInPlayArea ?? [];
  const tokens = Object.entries(player.promissoryTokens ?? {}).filter(
    ([noteId, holders]) => holders.length > 0 && notesInPlay.includes(noteId),
  );
  if (placed.length === 0 && tokens.length === 0) return null;

  return (
    <div className={styles.wrap} role="group" aria-label="PAX holdings">
      {placed.length > 0 && (
        <div className={styles.group} role="group" aria-label="Placed relics">
          <span className={styles.label}>Placed relics</span>
          {placed.map((relicId, index) => (
            <div key={`${relicId}-${index}`} className={styles.row}>
              <Relic relicId={relicId} />
              <span className={styles.text}>placed next to the board</span>
            </div>
          ))}
        </div>
      )}
      {tokens.length > 0 && (
        <div
          className={styles.group}
          role="group"
          aria-label="Support for the Throne control tokens"
        >
          <span className={styles.label}>Control tokens</span>
          {tokens.map(([noteId, holders]) => (
            <div key={noteId} className={styles.row}>
              <PromissoryNote promissoryNoteId={noteId} />
              <span className={styles.text}>
                {tokenHolders(holders)
                  .map(({ id, count }) => `${nameOf(id)}: ${count} control token${count === 1 ? "" : "s"}`)
                  .join(" · ")}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
