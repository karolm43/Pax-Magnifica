import { Dialog } from "@base-ui/react/dialog";
import { useRef, type CSSProperties, type HTMLAttributes, type ReactNode } from "react";
import { getPortalRoot } from "./overlays";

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
export function FullscreenWindow({ label, children, onClose, ...rest }: FullscreenWindowProps) {
  const popupRef = useRef<HTMLDivElement>(null);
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
        <Dialog.Popup ref={popupRef} initialFocus={popupRef} aria-label={label} {...rest}>
          {children}
        </Dialog.Popup>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
