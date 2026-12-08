import { useState } from "react";
import { Button } from "@/ds";
import { IconCards } from "@tabler/icons-react";
import { usePromissoryPlayability } from "@/api/useFactionComponents";
import { ActionCardPlayModal } from "@/domains/game-shell/components/TurnControls/ActionCardPlayModal";
import { getPromissoryNoteData } from "@/entities/lookup/promissoryNotes";
import { useFactionColors } from "@/hooks/useFactionColors";
import styles from "./ProductionOverlay.module.css";

/*
 * Trade Convoys (PAX / Black Spectrum, promissory_pax.py): "When 1 or more of your units use
 * PRODUCTION: You may reduce the combined PRODUCTION value of these units by up to 3, to a
 * minimum of 0. For each point reduced, gain 1 commodity. Then, return this card to the Hacan
 * player." The engine opens the note's reaction window during the production step (before the
 * first unit of the production), so the production window can offer the play in place instead of
 * only in the collapsed hand dock. Play goes through the usual note form (`ActionCardPlayModal`
 * kind="note"), like Military Support in the strategy window (T-0214).
 */

/** Asset id of Trade Convoys. The PAX note replaces the official one under the same id. */
export const TRADE_CONVOYS = "convoys";

type Playing = { noteId: string; name: string };

/** One row for the producing player while the note is playable - i.e. before the first order. */
export function TradeConvoysPrompt({
  playerId,
  disabled = false,
}: {
  playerId: string;
  disabled?: boolean;
}) {
  const [playing, setPlaying] = useState<Playing | null>(null);
  // `enabled` stays on: the query polls while the window is open, so the row disappears as soon
  // as the note stops being playable (played / the production started).
  const { data: notes } = usePromissoryPlayability(playerId, true);
  const colors = useFactionColors();
  const row = Object.values(notes ?? {}).find(
    (note) => note.template === TRADE_CONVOYS && note.playable,
  );
  if (!row) return null;
  const name = getPromissoryNoteData(row.note_id, colors)?.displayName ?? row.note_id;
  return (
    <div className={styles.noteRow} role="group" aria-label={`${name} can be played`}>
      <span className={styles.noteLabel}>
        <IconCards size={14} aria-hidden="true" /> You can play <b>{name}</b> before the first unit
        of this production.
        <small>Reduce PRODUCTION for commodities - the note&apos;s form asks how much.</small>
      </span>
      <Button
        size="xs"
        leftSection={<IconCards size={14} aria-hidden="true" />}
        disabled={disabled}
        onClick={() => setPlaying({ noteId: row.note_id, name })}
      >
        Play {name}
      </Button>
      {playing ? (
        <ActionCardPlayModal
          kind="note"
          cardId={playing.noteId}
          cardName={playing.name}
          playerId={playerId}
          onClose={() => setPlaying(null)}
          onPlayed={() => setPlaying(null)}
        />
      ) : null}
    </div>
  );
}
