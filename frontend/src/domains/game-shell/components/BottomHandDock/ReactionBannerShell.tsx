import {
  createContext,
  useCallback,
  useContext,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
  type Ref,
  type RefObject,
} from "react";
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

/**
 * CSS var on `<html>`: the bottom edge (px from the viewport top) of a floating banner, `0px`
 * otherwise. Decision windows (`AppModal`) start below it, so nothing covers the top slot
 * (layout rule 2026-12-09, T-0434).
 */
export const BANNER_SLOT_VAR = "--banner-slot-h";

function useBannerSlotHeight(ref: RefObject<HTMLElement | null>, floating: boolean) {
  useLayoutEffect(() => {
    const el = ref.current;
    const root = document.documentElement;
    if (!el || !floating) return;
    const write = () => {
      root.style.setProperty(BANNER_SLOT_VAR, `${Math.ceil(el.getBoundingClientRect().bottom)}px`);
    };
    write();
    const observer = typeof ResizeObserver !== "undefined" ? new ResizeObserver(write) : null;
    observer?.observe(el);
    window.addEventListener("resize", write);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", write);
      root.style.removeProperty(BANNER_SLOT_VAR);
    };
  }, [ref, floating]);
}

/**
 * The one frame of the top slot: in the row a window offers, otherwise fixed at the top of the
 * map under the top bar (HeldPlayBanner.module.css).
 */
function BannerFrame({
  label,
  stack = false,
  frameRef,
  children,
}: {
  label: string;
  stack?: boolean;
  frameRef?: Ref<HTMLElement>;
  children?: ReactNode;
}) {
  const slot = useSlotStore((s) => s.slot);
  const covered = useDomPresence(OTHER_WINDOW);
  const place = covered ? null : slot;
  const own = useRef<HTMLElement | null>(null);
  useBannerSlotHeight(own, !place);
  // Stable callback: a new one per render would detach/attach the frame and re-set the stack state.
  const setRef = useCallback(
    (el: HTMLElement | null) => {
      own.current = el;
      if (typeof frameRef === "function") frameRef(el);
      else if (frameRef) frameRef.current = el;
    },
    [frameRef],
  );
  // A stack is a region holding one `status` row per window; a lone shell is the status itself.
  const role = stack
    ? ({ role: "region" } as const)
    : ({ role: "status", "aria-live": "polite" } as const);
  const banner = (
    <aside
      ref={setRef}
      className={styles.banner}
      data-reaction-banner=""
      data-stack={stack ? "" : undefined}
      data-in-row={place ? "" : undefined}
      {...role}
      aria-label={label}
      {...tutorialTarget("reaction-banner")}
    >
      {children}
    </aside>
  );
  return place ? createPortal(banner, place) : banner;
}

/** `undefined` outside a stack; inside, the frame element (null until it is mounted). */
const StackContext = createContext<HTMLElement | null | undefined>(undefined);

/**
 * One top slot for both windows (T-0434, findings N8/N10): while a held play and/or a reaction
 * pause is live, ONE frame is drawn and each banner puts its row into it - the held play first -
 * instead of two shells painted on top of each other. The banner components stay where they are
 * in the tree (their timers and effects never remount); only their rows are portaled.
 */
export function ReactionBannerStack({
  live,
  label,
  children,
}: {
  /** Some window is open (held play or reaction pause). */
  live: boolean;
  /** Accessible name of the frame: the single window's name, or both. */
  label: string;
  children: ReactNode;
}) {
  const [frame, setFrame] = useState<HTMLElement | null>(null);
  return (
    <StackContext.Provider value={live ? frame : null}>
      {live && <BannerFrame stack label={label} frameRef={setFrame} />}
      {children}
    </StackContext.Provider>
  );
}

/**
 * Frame of one reaction banner. Inside a `ReactionBannerStack` it is a row of the shared frame
 * (`order` keeps the held play above the pause); alone it is its own frame.
 */
export function ReactionBannerShell({
  label,
  order = 0,
  children,
}: {
  label: string;
  /** Row order inside a stack: 0 = held play (first), 1 = reaction pause. */
  order?: number;
  children: ReactNode;
}) {
  const frame = useContext(StackContext);
  if (frame === undefined) return <BannerFrame label={label}>{children}</BannerFrame>;
  if (frame === null) return null;
  return createPortal(
    <div
      className={styles.row}
      role="status"
      aria-live="polite"
      aria-label={label}
      data-reaction-row=""
      data-order={order}
      style={{ order }}
    >
      {children}
    </div>,
    frame,
  );
}
