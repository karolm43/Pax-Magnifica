/**
 * The fixed "Back to /dev" chip of the dev preview pages (T-0157): a preview never traps the
 * viewer on a page whose only way out is the browser's back button. Dev-only in practice - the
 * pages that render it are reachable only through the `devRoutes` block of `main.tsx`.
 *
 * `action` puts extra chips (e.g. T-0158's "Replay") in the same fixed row, so a preview can offer
 * a rerun without measuring the back link's width.
 */
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import styles from "./DevBackLink.module.css";

export function DevBackLink({ action }: { action?: ReactNode }) {
  return (
    <div className={styles.bar}>
      {action}
      <Link to="/dev" className={styles.link}>
        ← Back to /dev
      </Link>
    </div>
  );
}

/** A chip in the fixed row beside the back link: same look, a button instead of a link. */
export function DevBarButton({ onClick, children }: { onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" className={styles.link} onClick={onClick}>
      {children}
    </button>
  );
}
