import type { ReactNode } from "react";
import styles from "./PlayerBoard.module.css";

/**
 * The one table surface of the Player tab: the faction sheet with its wings and, in front of it,
 * every card the player owns. Carries the shared piece chrome (`--piece-*`) and is the container
 * the pieces measure themselves against.
 */
export function Playmat({ label, children }: { label: string; children: ReactNode }) {
  return (
    <section className={styles.board} aria-label={label}>
      {children}
    </section>
  );
}
