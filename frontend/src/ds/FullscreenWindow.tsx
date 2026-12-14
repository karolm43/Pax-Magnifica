import { Dialog } from "@base-ui/react/dialog";
import cx from "clsx";
import { useRef, type CSSProperties, type HTMLAttributes, type ReactNode } from "react";
import { getPortalRoot } from "./overlays";
import { MoreBelowAnchor } from "./MoreBelowAnchor";
import styles from "./FullscreenWindow.module.css";

export type FullscreenWindowProps = Omit<HTMLAttributes<HTMLDivElement>, "role" | "aria-label"> & {
  /** Accessible name of the dialog (required: the window has no visible `title` slot). */
  label: string;
  children?: ReactNode;
  style?: CSSProperties;
  /**
   * Called when the user dismisses the window (Esc). Game windows normally are NOT
   * dismissable (they end when the game state moves on), so by default nothing closes them.
   */
  onClose?: () => void;
  /**
   * `layout="scene"` opts into the shared scene shell (T-0529, `FullscreenWindow.module.css`):
   * a fixed overlay centred in the free area below the top bar and the reaction banner slot,
   * with one scroll for tall panels and a "More below" cue. The direct child is the panel the
   * shell centres (keep it the only visible child, so audits can measure it via
   * `data-fullscreen-overlay`); the panel itself must not scroll. Without `layout` the window
   * is exactly as before: the caller owns all layout through `className`.
   */
  layout?: "scene";
  /**
   * Stacking layer of a scene shell, as a z-index variable value, e.g.
   * `sceneZ="var(--z-exploration-overlay)"` (layers live in `styles/zIndexVariables.css`).
   * Sets `--scene-z`, which the shell class reads; a `--scene-z` in `style` wins over this prop.
   * Defaults to `--z-overlay-window`.
   */
  sceneZ?: string;
} & { [dataAttribute: `data-${string}`]: string | number | boolean | undefined };

/**
 * A game window that takes over the screen (production, battle, invasion, exploration, setup).
 *
 * Built on the same base-ui `Dialog` as `Modal`, so it is a real modal: focus moves into the
 * window, Tab is trapped inside it, everything behind is hidden from assistive tech, and focus
 * returns to the previously focused element when the window unmounts. The caller keeps its own
 * layout through `className` (the window is mounted while it is open and unmounted when not).
 *
 * Clicking outside never closes it, and neither does focus leaving: these windows end when the
 * game state moves on, not by accident.
 */
export function FullscreenWindow({
  label,
  children,
  onClose,
  layout,
  sceneZ,
  className,
  style,
  ...rest
}: FullscreenWindowProps) {
  const popupRef = useRef<HTMLDivElement>(null);
  const isScene = layout === "scene";
  return (
    <Dialog.Root
      open
      modal
      onOpenChange={(open, details) => {
        if (open) return;
        if (details.reason === "escape-key" && onClose) onClose();
      }}
    >
      <Dialog.Portal container={getPortalRoot()}>
        <Dialog.Popup
          ref={popupRef}
          initialFocus={popupRef}
          aria-label={label}
          {...rest}
          className={cx(isScene && styles.sceneShell, className)}
          style={
            isScene && sceneZ
              ? ({ "--scene-z": sceneZ, ...style } as CSSProperties)
              : style
          }
        >
          {children}
          {/* The shell's one scroll cue: MoreBelowAnchor finds the popup as its parent element
              (it mounts with the popup, after this component's own effects - see its doc). */}
          {isScene ? <MoreBelowAnchor className={styles.sceneCue} /> : null}
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
