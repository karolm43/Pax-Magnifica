import { Tooltip, buttonClass } from "@/ds";
import type { GameState } from "@/entities/data/types";
import styles from "./HeldPlayBanner.module.css";

/** Ile sekund dodaje „More time” (RULES.md 54.11, `reaction_window.WAIT_EXTENSION_SECONDS`). */
export const MORE_TIME_SECONDS = 10;

/**
 * Copy for a viewer who is not deciding in the window: their own passed state (when eligible
 * and already passed) or a neutral waiting line. Never states why anyone passed, and never
 * reveals how many players passed — passes are private (RULES.md 54.11). The window label and
 * countdown are shown by the banner itself.
 */
export function waitingText(eligible: boolean, extensions: number): string {
  const base = eligible
    ? "You've passed. The window will close on its own."
    : "Waiting for reactions...";
  return extensions > 0 ? `${base} Someone asked for more time.` : base;
}

/**
 * Bluff auto-pass is on (RULES.md 54.13: Quick windows + bluff range > 0): the window may close
 * at a private random moment, so the countdown probes the server for release every second.
 */
export function bluffProbe(state: GameState | null | undefined): boolean {
  return Boolean(state?.quickReactionWindows) && (state?.reactionJitterSeconds ?? 0) > 0;
}

/** Head of a banner row, right side: the "Optional" mark of every window that may be passed, and the clock. */
export function BannerMeta({ deciding, clock }: { deciding: boolean; clock: string | null }) {
  if (!deciding && clock === null) return null;
  return (
    <div className={styles.meta}>
      {deciding && <span className={styles.tag}>Optional</span>}
      {clock !== null && <span className={styles.count} aria-label="Seconds left">{clock}</span>}
    </div>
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
