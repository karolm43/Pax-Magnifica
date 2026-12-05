import type { ReactNode } from "react";
import { createPortal } from "react-dom";
import { create } from "zustand";
import { useDomPresence } from "@/hooks/useDecisionZone";
import { tutorialTarget } from "@/domains/tutorial/targets";
import styles from "./HeldPlayBanner.module.css";

/**
 * A full-screen window may offer the reaction banners a place in its own layout (the status row of
 * the Galactic Council) instead of letting them float over its content.
 */
const useSlotStore = create<{ slot: HTMLElement | null }>(() => ({ slot: null }));

/** Ref callback for the element that takes the banners while it is mounted. */
export const reactionBannerSlot = (slot: HTMLElement | null) => useSlotStore.setState({ slot });

/** A full-screen window without a place of its own, opened above the one that has it. */
const OTHER_WINDOW = "[data-fullscreen-overlay]:not([data-council])";

/** Frame of both reaction banners: in the offered row, otherwise floating (HeldPlayBanner.module.css). */
export function ReactionBannerShell({ label, children }: { label: string; children: ReactNode }) {
  const slot = useSlotStore((s) => s.slot);
  const covered = useDomPresence(OTHER_WINDOW);
  const place = covered ? null : slot;
  const banner = (
    <aside
      className={styles.banner}
      data-reaction-banner=""
      data-in-row={place ? "" : undefined}
      role="status"
      aria-live="polite"
      aria-label={label}
      {...tutorialTarget("reaction-banner")}
    >
      {children}
    </aside>
  );
  return place ? createPortal(banner, place) : banner;
}