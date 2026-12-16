import type { ReactNode } from "react";
import styles from "./PageFrame.module.css";

type PageFrameProps = {
  title: string;
  back: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
};

/** Route owners supply the return target and actions; only the body scrolls. */
export function PageFrame({ title, back, actions, children, className }: PageFrameProps) {
  return (
    <div className={`${styles.frame} ${className ?? ""}`}>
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
