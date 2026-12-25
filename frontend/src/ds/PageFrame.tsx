import type { ReactNode } from "react";
import styles from "./PageFrame.module.css";

type PageFrameProps = {
  title: string;
  back: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  /**
   * A step on the way into a game (Play, lobby creator, online tables), not a reading page:
   * the full screen width, the artwork brighter behind the panels, a sentence-case title.
   */
  scene?: boolean;
};

/** Route owners supply the return target and actions; only the body scrolls. */
export function PageFrame({ title, back, actions, children, className, scene = false }: PageFrameProps) {
  return (
    <div className={`${styles.frame} ${scene ? styles.scene : ""} ${className ?? ""}`}>
      <header className={styles.bar}>
        <div className={styles.row}>
          <div className={styles.back}>{back}</div>
          <h1>{title}</h1>
          {actions}
        </div>
      </header>
      <main className={styles.body} aria-label={title}>
        <div className={styles.column}>{children}</div>
      </main>
    </div>
  );
}
