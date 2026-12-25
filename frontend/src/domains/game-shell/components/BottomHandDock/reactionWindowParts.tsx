import { Tooltip, buttonClass } from "@/ds";

/** Ile sekund dodaje „More time” (RULES.md 54.11, `reaction_window.WAIT_EXTENSION_SECONDS`). */
export const MORE_TIME_SECONDS = 10;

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
