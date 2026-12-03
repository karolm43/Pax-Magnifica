import type { ReactNode } from "react";
import styles from "./TablePanels.module.css";

/** A labelled area of the mat, with the same printed chrome as the sheet and its wings. */
export function Piece({
  label,
  title = label,
  count,
  aside,
  area,
  children,
}: {
  label: string;
  title?: string;
  count?: number;
  aside?: ReactNode;
  area?: string;
  children: ReactNode;
}) {
  return (
    <section className={styles.piece} data-area={area} aria-label={label}>
      <header className={styles.head}>
        <h3 className={styles.title}>{title}</h3>
        {count !== undefined && <span className={styles.count}>{count}</span>}
        {aside && <div className={styles.aside}>{aside}</div>}
      </header>
      {children}
    </section>
  );
}
