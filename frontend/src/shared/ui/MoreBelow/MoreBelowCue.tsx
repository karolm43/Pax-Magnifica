import { IconChevronDown } from "@tabler/icons-react";
import { buttonClass } from "@/ds";
import styles from "./MoreBelow.module.css";

/**
 * The "more below" cue of a scrolling box (pair it with `useMoreBelow`): a wrapper the consumer
 * places (usually a fade over the box's lower edge) and a ds button that scrolls on. The look of the
 * button is ds `buttonClass("default", "sm")` (32 px tall); only the wrapper's place and fade belong
 * to the consumer.
 */
export function MoreBelowCue({
  onClick,
  className,
  buttonClassName,
}: {
  onClick: () => void;
  /** The wrapper: position and fade, set by the consumer. */
  className?: string;
  /** Extra classes for the button (placement only, never its look). */
  buttonClassName?: string;
}) {
  return (
    <div className={className}>
      <button
        type="button"
        className={buttonClass("default", "sm", styles.btn, buttonClassName)}
        onClick={onClick}
      >
        <IconChevronDown size={14} aria-hidden="true" /> More below
      </button>
    </div>
  );
}
