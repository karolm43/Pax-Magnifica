import { useMemo, useState } from "react";
import { Button } from "@/ds";
import { IconCards } from "@tabler/icons-react";
import { useActivityFeed } from "@/api/useBoardEditor";
import { usePromissoryPlayability } from "@/api/useFactionComponents";
import { useNetworkMe } from "@/domains/network/useNetworkMe";
import { humanHandOwners } from "@/domains/offers/handReactions";
import { ActionCardPlayModal } from "@/domains/game-shell/components/TurnControls/ActionCardPlayModal";
import { getPromissoryNoteData } from "@/entities/lookup/promissoryNotes";
import { useFactionColors } from "@/hooks/useFactionColors";
import { PlayerTag } from "@/shared/ui/PlayerTag";
import { PromissoryNote } from "@/domains/player/components/PromissoryNote";
import styles from "../StrategyPrompt.module.css";

/*
 * Military Support (PAX / Black Spectrum, R67 §67.8): "When the Sol player performs the primary
 * or secondary ability of a strategy card: Place 2 infantry from your reinforcements on any
 * planet you control. Then, return this card to the Sol player."
 *
 * The engine opens the note's reaction window for its holder while the Sol player resolves the
 * strategy ability (`promissory_play.playability`, the `ms_secondary_window` provider), so the
 * strategy window can offer the play right here instead of only in the collapsed hand dock.
 * The note goes through the same form as a hand reaction (`ActionCardPlayModal` kind="note"),
 * so the planet is still picked on the map (RULES.md 61.2; AGENTS.md map-pick rule).
 */

/** Asset id of Military Support. The PAX note replaces the official one under the same id. */
export const MILITARY_SUPPORT = "ms";

type Playing = { playerId: string; noteId: string; name: string };

/**
 * One row per human hand at the screen that holds a currently playable Military Support. In a
 * network game only the local player's hand is queried (RULES.md 44.2); locally every human at
 * the screen is checked, like the hand-reaction rows in the decision centre.
 */
export function MilitarySupportPrompt() {
  const { data: me } = useNetworkMe();
  const { data: feed } = useActivityFeed();
  const owners = useMemo(() => humanHandOwners(me, feed?.players), [me, feed]);
  return (
    <>
      {owners.map((owner) => (
        <MilitarySupportRow key={owner} playerId={owner} />
      ))}
    </>
  );
}

function MilitarySupportRow({ playerId }: { playerId: string }) {
  const [playing, setPlaying] = useState<Playing | null>(null);
  // `enabled` stays on: the query polls while the window is open, so the row disappears as soon
  // as the note stops being playable (played / window closed).
  const { data: notes } = usePromissoryPlayability(playerId, true);
  const colors = useFactionColors();
  const row = Object.values(notes ?? {}).find(
    (note) => note.template === MILITARY_SUPPORT && note.playable,
  );
  if (!row) return null;
  const noteData = getPromissoryNoteData(row.note_id, colors);
  const name = noteData?.displayName ?? row.note_id;
  // T-0217: the note is the same ticket chip as in the hand and the player panel; the button has
  // the footer's size so the row's action reads like the window's own actions.
  return (
    <div
      className={`${styles.row} ${styles.noteRow}`}
      role="group"
      aria-label={`${name} can be played`}
    >
      <span className={styles.rowLabel}>
        <span className={styles.noteLine}>
          <PlayerTag playerId={playerId} size={14} />
          <span>can play</span>
          <span className={styles.noteChip}>
            {noteData ? <PromissoryNote promissoryNoteId={row.note_id} /> : <b>{name}</b>}
          </span>
        </span>
        <small>Place the infantry on a planet you control - pick the planet on the map.</small>
      </span>
      <Button
        leftSection={<IconCards size={16} aria-hidden="true" />}
        onClick={() => setPlaying({ playerId, noteId: row.note_id, name })}
      >
        Play {name}
      </Button>
      {playing ? (
        <ActionCardPlayModal
          kind="note"
          cardId={playing.noteId}
          cardName={playing.name}
          playerId={playing.playerId}
          onClose={() => setPlaying(null)}
          onPlayed={() => setPlaying(null)}
        />
      ) : null}
    </div>
  );
}
