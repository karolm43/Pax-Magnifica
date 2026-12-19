/**
 * The PAX expansion as a DLC tile (T-0081): icon, name, subtitle, one-line description
 * and the on/off switch, in the main-menu hero (`compact`, T-0744) and in the lobby
 * "Expansions (DLC)" section.
 *
 * Turning it on plays the activation once (~900 ms, CSS only): the laurel draws itself, a
 * gold light sweeps across the tile, the hexagon pulses, and the tile settles lit with an
 * "Enabled" tag. Turning it off is a quiet 200 ms fade. Nothing plays on the first render,
 * under reduced motion or in admin fast mode: then only the state changes. A guest sees the
 * same activation when the host's choice arrives, because only `enabled` drives it.
 */
import { useEffect, useState, type ReactNode } from "react";
import cx from "clsx";
import { PaxIcon, Switch } from "@/ds";
import { PAX_VERSION_LABEL } from "@/entities/data/officialSources";
import { useMotionPolicy } from "@/shared/motion/motionPolicy";
import styles from "./PaxDlcTile.module.css";

/** Length of the activation; the CSS keyframes end inside it. */
export const PAX_ACTIVATE_MS = 900;
/** Length of the fade back to the dim state. */
export const PAX_DEACTIVATE_MS = 200;

type Fx = "activate" | "deactivate" | null;

type Props = {
  enabled: boolean;
  onChange?: (enabled: boolean) => void;
  /** A guest's read-only copy of the host's choice. */
  disabled?: boolean;
  /** One line under the subtitle. */
  description?: string;
  /** Extra controls shown under the tile while it is on (lobby: Shard copies). */
  children?: ReactNode;
  className?: string;
  /**
   * Slim strip for the main-menu hero (T-0744): smaller icon well, an "Expansion" kicker in
   * place of the subtitle, so the DLC sits above the fold without pushing the nav away.
   */
  compact?: boolean;
};

export function PaxDlcTile({
  enabled,
  onChange,
  disabled,
  description = "Fan cards, amended agendas and a PAX relic deck.",
  children,
  className,
  compact = false,
}: Props) {
  const { reduced, fast } = useMotionPolicy();
  const [shown, setShown] = useState(enabled);
  const [fx, setFx] = useState<Fx>(null);

  // A real change of `enabled` (not the first render) picks the transition to play.
  if (shown !== enabled) {
    setShown(enabled);
    setFx(reduced || fast ? null : enabled ? "activate" : "deactivate");
  }

  useEffect(() => {
    if (!fx) return;
    const timer = window.setTimeout(
      () => setFx(null),
      fx === "activate" ? PAX_ACTIVATE_MS : PAX_DEACTIVATE_MS,
    );
    return () => window.clearTimeout(timer);
  }, [fx]);

  return (
    <div className={cx(styles.wrap, className)}>
      <div
        className={styles.tile}
        role="group"
        aria-label={`${PAX_VERSION_LABEL} expansion`}
        data-state={enabled ? "on" : "off"}
        data-fx={fx ?? undefined}
        data-size={compact ? "compact" : undefined}
      >
        <span className={styles.sweep} aria-hidden />
        <span className={styles.well} aria-hidden>
          <PaxIcon size={compact ? 26 : 40} className={styles.icon} />
        </span>
        <span className={styles.body}>
          <span className={styles.head}>
            <span className={styles.name}>{PAX_VERSION_LABEL}</span>
            <span className={styles.tag}>{enabled ? "Enabled" : "Off"}</span>
            {compact && <span className={styles.kicker}>Expansion</span>}
          </span>
          {!compact && <span className={styles.subtitle}>Pact of Amended eXpansions</span>}
          <span className={styles.description}>{description}</span>
        </span>
        <Switch
          className={styles.switch}
          classNames={{ track: styles.switchTrack }}
          checked={enabled}
          onChange={(event) => onChange?.(event.currentTarget.checked)}
          disabled={disabled}
          aria-label="PAX"
        />
      </div>
      {enabled && children}
    </div>
  );
}
