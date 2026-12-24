import { useId, type ReactNode } from "react";
import cx from "clsx";
import styles from "./Panel.module.css";

type Props = { title: ReactNode; meta?: ReactNode; className?: string; children: ReactNode };

/** One plate of the objectives page, in the colour and type of the game screen's columns. */
export function Panel({ title, meta, className, children }: Props) {
  const id = useId();
  return (
    <section className={cx(styles.panel, className)} aria-labelledby={id}>
      <header className={styles.head}>
        <h2 id={id}>{title}</h2>
        {meta}
      </header>
      {children}
    </section>
  );
}