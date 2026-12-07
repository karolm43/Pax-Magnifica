/**
 * The fixed "Back to /dev" chip of the dev preview pages (T-0157): a preview never traps the
 * viewer on a page whose only way out is the browser's back button. Dev-only in practice - the
 * pages that render it are reachable only through the `devRoutes` block of `main.tsx`.
 */
import { Link } from "react-router-dom";
import styles from "./DevBackLink.module.css";

export function DevBackLink() {
  return (
    <Link to="/dev" className={styles.link}>
      ← Back to /dev
    </Link>
  );
}
