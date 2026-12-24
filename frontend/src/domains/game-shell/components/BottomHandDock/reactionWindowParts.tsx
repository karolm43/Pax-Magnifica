import { Tooltip, buttonClass } from "@/ds";
import type { ReactionPlayableRow } from "./reactionPlayables";
import styles from "./HeldPlayBanner.module.css";

/** Ile sekund dodaje „More time” (RULES.md 54.11, `reaction_window.WAIT_EXTENSION_SECONDS`). */
export const MORE_TIME_SECONDS = 10;

/**
 * Copy for a viewer who is not deciding in the window: their own passed state (when eligible
 * and already passed) or a neutral waiting line. Never states why anyone passed, and never
 * reveals how many players passed — passes are private (RULES.md 54.11).
 */
export function waitingText(eligible: boolean, extensions: number, canPass = false): string {
  const base = canPass
    ? "The game has passed for you. Click Pass too if you do not need the time."
    : eligible
      ? "You've passed. The window will close on its own."
      : "Waiting for reactions...";
  return extensions > 0 ? `${base} Someone asked for more time.` : base;
}

/**
 * Head of a banner row, right side: the "Optional" mark of every window that may be passed, and the
 * longest time the window may last (54.11). It does not count down: the window closes earlier, at a
 * moment only the server knows. `null` = no time limit (alone against bots).
 */
export function BannerMeta({ deciding, longest }: { deciding: boolean; longest: number | null }) {
  if (!deciding && longest === null) return null;
  return (
    <div className={styles.meta}>
      {deciding && <span className={styles.tag}>Optional</span>}
      {longest !== null && (
        <span className={styles.tag} title="The window closes by itself at a hidden moment.">
          up to {longest} s
        </span>
      )}
    </div>
  );
}

/**
 * The viewer's own playable cards with their full catalogue text (T-0886): readable
 * without a click, from this viewer's rows only - never another player's hand.
 */
export function PlayableTexts({ rows }: { rows: ReactionPlayableRow[] }) {
  if (rows.length === 0) return null;
  return (
    <ul aria-label="Cards you can play">
      {rows.map((row) => (
        <li key={row.key}>
          <b>{row.name}</b>
          {row.text ? ` - ${row.text}` : ""}
        </li>
      ))}
    </ul>
  );
}

/**
 * "More time": +10s once per window. Available to every eligible player (also one who already
 * passed), so asking says nothing about their hand. Others only see that someone asked.
 */
export function MoreTimeButton({ asked, onAsk }: { asked: boolean; onAsk: () => void }) {
  return (
    <Tooltip
      label={
        asked
          ? "You already asked for more time in this window."
          : `Give everyone ${MORE_TIME_SECONDS} more seconds (once per window). Nobody sees who asked.`
      }
      multiline
      w={240}
    >
      <button
        type="button"
        className={buttonClass("subtle", "xs")}
        disabled={asked}
        onClick={onAsk}
      >
        +{MORE_TIME_SECONDS}s
      </button>
    </Tooltip>
  );
}
