// PAX 1.0 badge for the lobby/setup and the game header: plain text chip today,
// the final look comes in T-0081. Official games render nothing.
import styles from "./PaxBadge.module.css";

type Props = {
  /** Content set of the game (`decks.content_set === "pax-1.0"`) or the host's setup choice. */
  pax: boolean;
  className?: string;
};

export function PaxBadge({ pax, className }: Props) {
  if (!pax) return null;
  return (
    <span
      className={className ? `${styles.badge} ${className}` : styles.badge}
      title="PAX 1.0 content set"
      aria-label="PAX 1.0 game"
    >
      PAX 1.0
    </span>
  );
}
