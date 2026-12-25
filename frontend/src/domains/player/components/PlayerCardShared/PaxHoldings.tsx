import type { PlayerData } from "@/entities/data/types";
import { getTableName } from "@/entities/game/playerUtils";
import { PromiseCards } from "@/domains/player/components/PromiseCard/PromiseCard";
import { PromissoryNote } from "@/domains/player/components/PromissoryNote";
import { Relic } from "@/domains/player/components/Relic";
import { PaxSeal } from "@/shared/ui/PaxCardMark";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import styles from "./PaxHoldings.module.css";

/*
 * PAX holdings the ordinary rack cannot place: a relic lying next to the board (Luxarch Treatise)
 * and Support for the Throne control tokens. Both are public, both belong to the player whose
 * panel this is; render nothing in an official game.
 *
 * Look (T-0217): one hairline-topped block under the rack, headed by the PAX seal (the only PAX
 * marker). Each kind is a row: the same chip the rack uses on the left, a quiet detail on the
 * right - for tokens, every holder as a `PlayerTag` with a tabular "x N" count.
 */

function tokenHolders(tokens: string[]): { id: string; count: number }[] {
  const counts = new Map<string, number>();
  for (const id of tokens) counts.set(id, (counts.get(id) ?? 0) + 1);
  return [...counts].map(([id, count]) => ({ id, count }));
}

/**
 * What lies under the rack in the Player tab and the sidebar: promise cards (T-0889, any game) and PAX holdings.
 * The promises are here and not in `ObjectivesRack`: the rack knows no player and is left out when it is empty.
 */
export function PaxHoldings({ player, players }: { player: PlayerData; players: PlayerData[] }) {
  return (
    <>
      <PromiseCards playerId={player.discordId} />
      <PaxBlock player={player} players={players} />
    </>
  );
}

function PaxBlock({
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
      <div className={styles.head}>
        <PaxSeal label="PAX component" className={styles.seal} />
        <span className={styles.title}>PAX holdings</span>
      </div>
      {placed.length > 0 && (
        <div className={styles.group} role="group" aria-label="Placed relics">
          <span className={styles.label}>Placed relics</span>
          {placed.map((relicId, index) => (
            <div key={`${relicId}-${index}`} className={styles.row}>
              <span className={styles.chip}>
                <Relic relicId={relicId} />
              </span>
              <span className={styles.detail}>placed next to the board</span>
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
              <span className={styles.chip}>
                <PromissoryNote promissoryNoteId={noteId} />
              </span>
              <ul className={styles.holders} aria-label="Token holders">
                {tokenHolders(holders).map(({ id, count }) => {
                  const seat = byId.get(id);
                  const name = nameOf(id);
                  return (
                    <li
                      key={id}
                      className={styles.holder}
                      aria-label={`${name}: ${count} control token${count === 1 ? "" : "s"}`}
                    >
                      <PlayerTag
                        playerId={id}
                        size={14}
                        known={{ name, faction: seat?.faction, color: seat?.color }}
                      />
                      <span className={styles.count} aria-hidden="true">
                        ×{count}
                      </span>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
