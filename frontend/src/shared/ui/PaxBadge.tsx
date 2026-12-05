// PAX 1.0 badge for the lobby/setup top bar and the game header (T-0081): the PAX mark
// (hexagon in a laurel wreath) and the name. Official games render nothing.
import { PaxIcon } from "@/ds";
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
      title="PAX 1.0 · Pact of Amended eXpansions"
      aria-label="PAX 1.0 game"
    >
      <PaxIcon size={14} className={styles.icon} />
      PAX 1.0
    </span>
  );
}
