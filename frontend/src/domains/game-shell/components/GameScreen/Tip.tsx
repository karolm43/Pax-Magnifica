import type { ReactNode } from "react";
import styles from "./Tip.module.css";

/** Name of an icon button or a count, shown by its parent on hover and keyboard focus. The parent carries the
 *  same words as its accessible name, so the tip itself is hidden from readers. */
export const Tip = ({ children }: { children: ReactNode }) => (
  <span className={styles.tip} data-tip aria-hidden="true">{children}</span>
);
