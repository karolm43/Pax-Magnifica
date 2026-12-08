import cx from "clsx";
import { TimingText } from "@/shared/rulesText/TimingText";
import styles from "./RulesText.module.css";

/*
 * Printed rules text of the player zone - leader cards, faction abilities, unit abilities. One
 * typeface, size and timing-window style for all of them, so the board reads as one sheet, and
 * every timing window inside the text is printed like the header one (T-0232).
 */
export function RulesText({
  timing,
  text,
  className,
}: {
  /** Timing window ("When a player spends resources to research:"), on its own line. */
  timing?: string | null;
  text?: string;
  className?: string;
}) {
  if (!timing && !text) return null;
  return (
    <p className={cx(styles.rules, className)}>
      <TimingText
        timing={timing}
        text={text}
        windowClassName={styles.window}
        clauseClassName={styles.clause}
      />
    </p>
  );
}
