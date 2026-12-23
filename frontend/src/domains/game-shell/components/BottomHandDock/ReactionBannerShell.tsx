import {
  createContext,
  useCallback,
  useContext,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type MouseEvent as ReactMouseEvent,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
  type Ref,
  type RefObject,
} from "react";
import { createPortal } from "react-dom";
import { IconGripHorizontal } from "@tabler/icons-react";
import { useDraggablePanel } from "@/hooks/useDraggablePanel";
import { create } from "zustand";
import { useDomPresence } from "@/hooks/useDecisionZone";
import { UI_SCALE_EVENT, clientToLayoutPx } from "@/utils/layoutViewport";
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
      // Layout px (T-0703): the rect is client px, the CSS var is consumed as layout px.
      root.style.setProperty(
        BANNER_SLOT_VAR,
        `${Math.ceil(clientToLayoutPx(el.getBoundingClientRect().bottom))}px`,
      );
    };
    write();
    const observer = typeof ResizeObserver !== "undefined" ? new ResizeObserver(write) : null;
    observer?.observe(el);
    window.addEventListener("resize", write);
    window.addEventListener(UI_SCALE_EVENT, write);
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", write);
      window.removeEventListener(UI_SCALE_EVENT, write);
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
  // The player may move it (T-0867); a moved banner gives the top slot back to the other windows.
  const drag = useDraggablePanel("reaction");
  const moved = drag.isMoved && !place;
  useBannerSlotHeight(own, !place && !moved);
  const dragRef = drag.ref;
  // Stable callback: a new one per render would detach/attach the frame and re-set the stack state.
  const setRef = useCallback(
    (el: HTMLElement | null) => {
      own.current = el;
      dragRef(el);
      if (typeof frameRef === "function") frameRef(el);
      else if (frameRef) frameRef.current = el;
    },
    [frameRef, dragRef],
  );
  const grip = !place && (
    <span className={styles.grip} title="Drag to move · double-click resets position">
      <IconGripHorizontal size={14} aria-hidden="true" />
    </span>
  );
  const grab = place
    ? {}
    : {
        onPointerDown: (event: ReactPointerEvent) => {
          if (!(event.target as HTMLElement).closest("button, a, summary, [role=button]")) drag.onHandlePointerDown(event);
        },
        onDoubleClick: (event: ReactMouseEvent) => {
          if (!(event.target as HTMLElement).closest("button, a, summary, [role=button]")) drag.reset();
        },
      };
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
      data-draggable-panel={place ? undefined : ""}
      data-dragging={drag.isDragging || undefined}
      // Moved or not, it stays under the top bar.
      style={moved ? { ...drag.style, transform: "none", top: `max(var(--map-viewport-top, 0px), ${drag.style.top}px)` } : undefined}
      {...grab}
      {...role}
      aria-label={label}
      {...tutorialTarget("reaction-banner")}
    >
      {grip}
      {children}
    </aside>
  );
  return place ? createPortal(banner, place) : banner;
}

/** `undefined` outside a stack; inside, the frame element (null until it is mounted). */
const StackContext = createContext<HTMLElement | null | undefined>(undefined);

type StackRows = {
  /** Row orders of the live banners. */
  live: readonly number[];
  report: (order: number, live: boolean) => void;
};

const RowsContext = createContext<StackRows | null>(null);

/**
 * Whether both windows are live (T-0563, AG-16): the rows then go compact, with one "What just
 * happened" for both. Each banner reports its own row; outside a stack the banner is alone.
 */
export function useBannerStacked(order: number, live: boolean): boolean {
  const rows = useContext(RowsContext);
  const report = rows?.report;
  // Layout effect: the rows go compact before the first paint.
  useLayoutEffect(() => {
    if (!report || !live) return;
    report(order, true);
    return () => report(order, false);
  }, [report, order, live]);
  return (rows?.live.length ?? 0) > 1;
}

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
  const [liveRows, setLiveRows] = useState<readonly number[]>([]);
  const report = useCallback((order: number, isLive: boolean) => {
    setLiveRows((prev) => {
      if (prev.includes(order) === isLive) return prev;
      return isLive ? [...prev, order] : prev.filter((row) => row !== order);
    });
  }, []);
  const rows = useMemo(() => ({ live: liveRows, report }), [liveRows, report]);
  return (
    <StackContext.Provider value={live ? frame : null}>
      <RowsContext.Provider value={rows}>
        {live && <BannerFrame stack label={label} frameRef={setFrame} />}
        {children}
      </RowsContext.Provider>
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
