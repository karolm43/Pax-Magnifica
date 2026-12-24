import type { ReactNode } from "react";
import styles from "./FullscreenWindow.module.css";

export type SceneHeadingProps = {
  /** Leading icon (decorative; pass it with `aria-hidden`). */
  icon?: ReactNode;
  title: ReactNode;
  /** Location line under / beside the title. */
  subtitle?: ReactNode;
  /** The acting player (faction icon + name), shown before the actions. */
  who?: ReactNode;
  /** Tooltip naming the player's role, e.g. "Active player". */
  whoTitle?: string;
  className?: string;
  /** Header actions (Hide, help...), right-aligned. */
  children?: ReactNode;
};

/**
 * The title bar of a scene window (`FullscreenWindow layout="scene"` and the invasion scene):
 * icon + title + `<small>` location on the left, an empty centre spacer, player and actions on the
 * right. The look is the shared `[data-scene-heading]` skin in `FullscreenWindow.module.css`.
 */
export function SceneHeading({
  icon,
  title,
  subtitle,
  who,
  whoTitle,
  className,
  children,
}: SceneHeadingProps) {
  return (
    <header className={className} data-scene-heading="">
      <span>
        {icon}
        {title}
        {subtitle != null && <small>{subtitle}</small>}
      </span>
      <span aria-hidden="true" />
      <span className={styles.sceneActions}>
        {who != null && (
          <span className={styles.sceneWho} title={whoTitle}>
            {who}
          </span>
        )}
        {children}
      </span>
    </header>
  );
}
