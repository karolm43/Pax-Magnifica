import styles from "./RelicOwnerRing.module.css";
import look from "./RelicLook.module.css";

/**
 * Owner ring of a PAX relic unit (T-0177, look T-0178): a band in the owner's colour (`--owner-rgb`,
 * set by `Unit` from the owner's `colorAlias`) between a hairline of relic light and one of obsidian,
 * so even a black owner reads. The shared relic sprite has no banner of its own: the band is what
 * tells whose it is. Radii in a 100-unit box, so the ring scales with the unit.
 */
export function RelicOwnerRing() {
  return (
    <svg
      className={styles.ring}
      data-relic-ring=""
      viewBox="0 0 100 100"
      aria-hidden="true"
      focusable="false"
    >
      <circle className={styles.band} cx="50" cy="50" r="45" />
      <circle className={styles.outer} cx="50" cy="50" r="49.3" />
      <circle className={styles.inner} cx="50" cy="50" r="40.7" />
    </svg>
  );
}

/** The relic aura behind the hull (T-0178): one dim tone of relic light, a slow breath. */
export function RelicAura() {
  return <span className={look.aura} data-relic-aura="" aria-hidden="true" />;
}
