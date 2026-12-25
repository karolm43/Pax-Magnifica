import { useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { getPortalRoot } from "@/ds";
import { TABLE_SCROLLER_ATTR } from "@/domains/navigation/tableNav";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import {
  clientRectToLayoutRect,
  layoutPointToClientPoint,
  layoutViewportSize,
} from "@/utils/layoutViewport";
import { TUTORIAL_ATTR, TUTORIAL_TARGETS, findTutorialTarget, type TutorialTargetId } from "./targets";
import {
  isHuge,
  joinTouching,
  outside,
  placeCallout,
  ringBox,
  type Box,
  type Placement,
  type Size,
  type Surroundings,
} from "./placement";
import styles from "./TutorialSpotlight.module.css";

/** The screen may still be scrolling to the region's place: look again once it has settled. */
const SETTLE_MS = 700;
/** Closer than this to the edge of its scroller a region does not count as visible (px). */
const EDGE = 16;
/** Height of the callout folded to one line (px), until it has been measured. */
const FOLDED_HEIGHT = 46;
/** How long a started animation/transition is watched frame by frame (ms). */
const FOLLOW_MS = 1200;
/** One more look after an animation ends: its last frame may move the target still (ms). */
const TAIL_MS = 160;

/** What the player reads or presses while the callout is there: never covered. */
const KEEP = [
  // The full trail is already an open dialog. More stays mounted for its modal owners.
  "#game-tools:not([hidden])",
  "[data-decision-zone]:not([data-collapsed])",
  '[role="dialog"][data-open]',
  '[role="alertdialog"][data-open]',
  "[data-fullscreen-overlay] button",
  "[data-fullscreen-overlay] input",
  '[data-tutorial-id="hand"]',
  '[data-tutorial-id="turn-controls"]',
  '[data-tutorial-id="own-strategy-card"]',
  '[data-tutorial-id="tactical-action"]',
  // The cards and the banner's own controls: Collapse/Expand, "Skip phase", "Next phase".
  '[data-tutorial-id="strategy-cards"] button',
  '[data-tutorial-id="strategy-cards"] ol',
  '[data-tutorial-id="strategy-cards"] h2',
  '[data-tutorial-id="phase-panel"]',
  '[data-tutorial-id="main-tabs"]',
  '[data-tutorial-id="economy"]',
  '[data-tutorial-id="seat-bar"]',
  "header",
  // The agenda: the card the vote is about, the outcomes, the planets and the two buttons.
  '[data-tutorial-id="agenda-card"]',
  '[data-tutorial-id="agenda-outcomes"]',
  '[data-tutorial-id="agenda-planets"]',
  '[data-tutorial-id="agenda-cast"]',
  '[data-tutorial-id="agenda-abstain"]',
  '[data-tutorial-id="agenda-map-pick"]',
  // The table's seats: each shows that player's remaining votes - the vote is read from them.
  "[data-seat]",
  // The status window: the buttons that end the player's step.
  '[data-tutorial-id="status-score"]',
  '[data-tutorial-id="status-finish"]',
  '[data-tutorial-id="status-reveal"]',
  '[data-tutorial-id="status-continue"]',
  '[data-tutorial-id="status-tokens"]',
  '[data-tutorial-id="status-confirm"]',
  // The seat buttons on the players' fields on the board: never covered.
  "button[aria-label^='Go to ']",
].join(",");
/** The other panels: covered only without a better place. */
const AVOID = [
  '[data-tutorial-id="map-toolbar"]',
  '[data-tutorial-id="board-hud"]',
  '[data-tutorial-id="chat"]',
  '[data-tutorial-id="search"]',
  '[data-tutorial-id="map-lenses"]',
  "[data-draggable-panel]",
].join(",");
/** Windows with their own layer above the tutorial. */
const WINDOW = ".ds-modal-backdrop, [role='dialog'][data-open], [role='alertdialog'][data-open]";

/** The scroller a region lies in; null for the fixed panels and bars around it. */
function scrollerOf(el: HTMLElement): HTMLElement | null {
  for (let node = el.parentElement; node && node !== document.body; node = node.parentElement) {
    const { overflowY, position } = getComputedStyle(node);
    if (position === "fixed") return null;
    if (/auto|scroll/.test(overflowY) && node.scrollHeight > node.clientHeight) return node;
  }
  return null;
}

/** Brings a region that is off screen, or only just on it, to the middle; a tall one to the top. */
function bringIntoView(el: HTMLElement) {
  const room = scrollerOf(el);
  if (!room || typeof room.scrollTo !== "function") return;
  // Layout px (T-0703): the scroll deltas below feed scrollTop/scrollLeft.
  const r = clientRectToLayoutRect(el.getBoundingClientRect());
  const view = clientRectToLayoutRect(room.getBoundingClientRect());
  const tall = r.height > view.height * 0.8;
  const visible =
    r.top >= view.top + EDGE &&
    (tall ? r.top < view.top + view.height * 0.3 : r.bottom <= view.bottom - EDGE) &&
    (r.width > view.width || (r.left >= view.left && r.right <= view.right));
  if (visible) return;
  const top = tall ? r.top - view.top - EDGE : r.top + r.height / 2 - view.top - view.height / 2;
  const left = r.width > view.width ? 0 : r.left + r.width / 2 - view.left - view.width / 2;
  room.scrollTo({
    top: room.scrollTop + top,
    left: room.scrollLeft + left,
    behavior: prefersReducedMotion() ? "auto" : "smooth",
  });
}

const boxOf = (el: Element): Box => {
  // Layout px (T-0703): rings are positioned with style left/top/width/height.
  const r = clientRectToLayoutRect(el.getBoundingClientRect());
  return {
    top: Math.round(r.top),
    left: Math.round(r.left),
    width: Math.round(r.width),
    height: Math.round(r.height),
  };
};

const onBoard = (el: HTMLElement) => el.dataset.searchScope?.startsWith("map") ?? false;

/** Another panel or window lies over the middle of it, so a ring would mark the wrong thing. */
function isCovered(el: HTMLElement, box: Box, callout: Element | null): boolean {
  if (typeof document.elementFromPoint !== "function") return false;
  // elementFromPoint takes client px; the box is layout px (T-0703).
  const centre = layoutPointToClientPoint({
    x: box.left + box.width / 2,
    y: box.top + box.height / 2,
  });
  const top = document.elementFromPoint(centre.x, centre.y);
  if (!top || el.contains(top) || top.contains(el) || callout?.contains(top)) return false;
  // Pieces and planets lie on a system; only what is not part of the table covers it.
  const table = el.closest(`[${TABLE_SCROLLER_ATTR}]`);
  if (table?.contains(top)) return false;
  return true;
}

/** `open`: only its corners are drawn (places on the board, groups of cards). */
type Ring = Box & { open: boolean };
/** `covered`: something lies over every target that would be on screen. */
type Screen = { rings: Ring[]; covered: boolean; viewport: Size; around: Surroundings };

/** The panel scrolled the target out of sight: a ring there would mark the wrong place. */
function scrolledAway(el: HTMLElement, box: Box): boolean {
  const room = scrollerOf(el);
  if (!room) return false;
  return outside(box, boxOf(room));
}

function measure(targets: HTMLElement[], callout: HTMLElement | null): Screen {
  const viewport = layoutViewportSize();
  const places: Ring[] = [];
  const regions: Box[] = [];
  let hidden = 0;
  for (const el of targets) {
    const box = boxOf(el);
    const ring = ringBox(box, viewport);
    if (!ring) continue;
    // A target clipped by its own scroll container is not on screen at all.
    if (scrolledAway(el, box)) continue;
    if (isCovered(el, box, callout)) {
      hidden += 1;
      continue;
    }
    // The board is everywhere: a frame around it would point at nothing.
    if (el.getAttribute(TUTORIAL_ATTR) === TUTORIAL_TARGETS.map) continue;
    if (onBoard(el) || isHuge(ring, viewport)) places.push({ ...ring, open: true });
    else regions.push(ring);
  }
  const rings = [
    ...joinTouching(regions).map(({ joined, ...box }) => ({ ...box, open: joined })),
    ...places,
  ];
  const boxes = (selector: string) =>
    callout === null
      ? []
      : [...document.querySelectorAll(selector)]
          .filter((el) => !callout.contains(el))
          .map(boxOf)
          .filter((box) => box.width > 0 && box.height > 0 && !isHuge(box, viewport));
  return { rings, covered: hidden > 0 && rings.length === 0, viewport, around: { keep: boxes(KEEP), avoid: boxes(AVOID) } };
}

/**
 * Live picture of the screen: the targets and what lies around them. A ring follows its target
 * whenever it moves: the window or the page is resized or scrolled, content arrives, a panel
 * finishes its entry animation, a stylesheet variable moves it, fonts or pictures load. There is
 * no timer running all the time: each change asks for one look (coalesced to a frame), and an
 * animation is watched frame by frame only until it ends.
 */
function useScreen(targets: HTMLElement[], callout: { current: HTMLElement | null }): Screen | null {
  const [screen, setScreen] = useState<Screen | null>(null);
  const latest = useRef(targets);
  latest.current = targets;
  // The same elements in a new array are no reason to start over.
  const same = useRef<HTMLElement[]>([]);
  if (same.current.length !== targets.length || same.current.some((el, i) => el !== targets[i])) {
    same.current = targets;
  }
  const elements = same.current;

  useLayoutEffect(() => {
    let last = "";
    let frame = 0;
    let until = 0;
    const look = () => {
      const next = measure(latest.current, callout.current);
      const text = JSON.stringify(next);
      if (text === last) return;
      last = text;
      setScreen(next);
    };
    /** Measures on the next frame; a burst of changes costs one measurement. */
    const soon = () => follow(0);
    /**
     * Keeps measuring every frame until `ms` from now (an animation, a smooth scroll, a moving
     * window), then stops. Called by an event, never started on its own.
     */
    function follow(ms: number) {
      until = Math.max(until, performance.now() + ms);
      if (frame) return;
      const tick = (now: number) => {
        frame = 0;
        look();
        if (now < until) frame = requestAnimationFrame(tick);
      };
      frame = requestAnimationFrame(tick);
    }

    look();
    const startMove = () => follow(FOLLOW_MS);
    const endMove = () => follow(TAIL_MS);
    window.addEventListener("resize", soon);
    // Capture: every scroller counts, not only the page (the board drag-scrolls too).
    window.addEventListener("scroll", soon, true);
    document.addEventListener("animationstart", startMove, true);
    document.addEventListener("animationend", endMove, true);
    document.addEventListener("animationcancel", endMove, true);
    document.addEventListener("transitionrun", startMove, true);
    document.addEventListener("transitionend", endMove, true);
    document.addEventListener("transitioncancel", endMove, true);
    // Pictures and (below) fonts change the size of what surrounds the target.
    document.addEventListener("load", soon, true);
    // The hand dock writes --hand-dock-clear on <html>: a window above it moves at once.
    const rootObserver =
      typeof MutationObserver === "undefined"
        ? null
        : new MutationObserver(soon);
    rootObserver?.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["style", "class"],
    });
    // Content arrives (objectives, a voter's seat), a panel is rendered or replaced.
    const pageObserver =
      typeof MutationObserver === "undefined"
        ? null
        : new MutationObserver(soon);
    pageObserver?.observe(document.body, {
      childList: true,
      subtree: true,
      characterData: true,
      attributeFilter: ["hidden"],
    });
    // A parent or the target itself changes size without any DOM change seen above.
    const resized = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(soon);
    for (const el of latest.current) {
      resized?.observe(el);
      if (el.offsetParent instanceof HTMLElement) resized?.observe(el.offsetParent);
    }
    if (callout.current) resized?.observe(callout.current);
    if (typeof document.fonts?.ready?.then === "function") void document.fonts.ready.then(soon);
    document.fonts?.addEventListener?.("loadingdone", soon);
    return () => {
      if (frame) cancelAnimationFrame(frame);
      window.removeEventListener("resize", soon);
      window.removeEventListener("scroll", soon, true);
      document.removeEventListener("animationstart", startMove, true);
      document.removeEventListener("animationend", endMove, true);
      document.removeEventListener("animationcancel", endMove, true);
      document.removeEventListener("transitionrun", startMove, true);
      document.removeEventListener("transitionend", endMove, true);
      document.removeEventListener("transitioncancel", endMove, true);
      document.removeEventListener("load", soon, true);
      document.fonts?.removeEventListener?.("loadingdone", soon);
      rootObserver?.disconnect();
      pageObserver?.disconnect();
      resized?.disconnect();
    };
  }, [elements, callout]);

  return screen;
}

export type CalloutState = {
  /** Folded to one line: by the player, or because there is no room beside the target. */
  folded: boolean;
  setFolded: (folded: boolean) => void;
};

/**
 * Rings and the callout of the tutorial (Layer 1), the same for the tour and the live guides.
 * Every target gets a thin ring, places on the board only its corners (the board lights legal
 * places itself). `spotlight` also dims the screen around a single target; `pulse` is the ring
 * alone, pulsing ("Show me"). The callout is laid beside the first target, joined to it by a fine
 * line, and covers neither a target nor what the player has to read or press (`placement.ts`).
 * The rings never take pointer events; only the callout is interactive.
 */
export function TutorialSpotlight({
  target,
  variant = "spotlight",
  step = "",
  label,
  role = "dialog",
  hideCovered = false,
  aboveWindows = false,
  children,
}: {
  /** Target id (resolved with `findTutorialTarget`) or elements already resolved. */
  target: TutorialTargetId | HTMLElement | HTMLElement[] | null;
  variant?: "spotlight" | "task" | "pulse";
  /** What the callout is about: another step may lie elsewhere and starts unfolded. */
  step?: string;
  /** Accessible name of the callout. */
  label?: string;
  role?: "dialog" | "status";
  /** Out of sight while the player has opened something over the targets. */
  hideCovered?: boolean;
  /**
   * Above a window the step itself opened (the dossier a "right-click a system" step asks for,
   * the Chronicle a task opens). Only while the game asks nothing of the player: a decision
   * window always stays on top.
   */
  aboveWindows?: boolean;
  /** Callout content (not for `pulse`). */
  children?: ReactNode | ((state: CalloutState) => ReactNode);
}) {
  const found = typeof target === "string" ? findTutorialTarget(target) : target;
  const targets = Array.isArray(found) ? found : found ? [found] : [];
  const first = targets[0] ?? null;
  const pointer = variant === "pulse";
  const showCallout = !pointer && children != null;

  const calloutRef = useRef<HTMLDivElement>(null);
  const screen = useScreen(targets, calloutRef);
  /** Size of the unfolded callout of this step. */
  const [full, setFull] = useState<{ step: string; size: Size } | null>(null);
  const [byHand, setByHand] = useState<{ step: string; folded: boolean } | null>(null);
  const previous = useRef<{ step: string; top: number; left: number } | null>(null);

  // A target off screen (a field beside the board) is scrolled into view, once per step.
  useLayoutEffect(() => {
    if (!first || pointer || targets.length > 1) return;
    bringIntoView(first);
    const timer = window.setTimeout(() => bringIntoView(first), SETTLE_MS);
    return () => window.clearTimeout(timer);
  }, [first, pointer]);

  const size = full?.step === step ? full.size : null;
  const choice = byHand?.step === step ? byHand.folded : null;

  const placed = useMemo((): { place: Placement; folded: boolean } | null => {
    if (!screen || !size || !showCallout) return null;
    const at = previous.current?.step === step ? previous.current : null;
    const lay = (folded: boolean) =>
      placeCallout(
        screen.rings,
        folded ? { width: size.width, height: FOLDED_HEIGHT } : size,
        screen.viewport,
        screen.around,
        at,
      );
    const open = choice === true ? null : lay(false);
    if (open && (open.clear || choice === false)) return { place: open, folded: false };
    return { place: lay(true), folded: true };
  }, [screen, size, step, choice, showCallout]);

  useLayoutEffect(() => {
    if (placed) previous.current = { step, top: placed.place.top, left: placed.place.left };
  }, [placed, step]);

  const folded = placed?.folded ?? false;
  // The unfolded size; a tick that changes the text measures again.
  useLayoutEffect(() => {
    const node = calloutRef.current;
    if (!node || folded) return;
    const look = () => {
      const next = { width: node.offsetWidth, height: node.offsetHeight };
      setFull((prev) =>
        prev?.step === step && prev.size.width === next.width && prev.size.height === next.height
          ? prev
          : { step, size: next },
      );
    };
    look();
    const observer = typeof ResizeObserver === "function" ? new ResizeObserver(look) : null;
    observer?.observe(node);
    return () => observer?.disconnect();
  });

  const portal = getPortalRoot() ?? document.body;
  const rings = screen?.rings ?? [];
  const dims = variant === "spotlight" && rings.length === 1 && !rings[0].open;
  const inWindow = first?.closest(WINDOW) != null;
  const line = placed?.place.pointer;

  return createPortal(
    <>
      {rings.map((ring, index) => (
        <div
          key={index}
          className={styles.ring}
          data-variant={variant}
          data-dims={dims || undefined}
          data-open-frame={ring.open || undefined}
          data-in-window={inWindow || undefined}
          aria-hidden="true"
          style={{ top: ring.top, left: ring.left, width: ring.width, height: ring.height }}
        />
      ))}
      {line && rings.length > 0 && (
        <svg
          className={styles.line}
          data-in-window={inWindow || undefined}
          data-over-window={aboveWindows || undefined}
          aria-hidden="true"
        >
          <line {...line} />
          <circle cx={line.x2} cy={line.y2} r={3.5} />
        </svg>
      )}
      {showCallout && (
        <div
          ref={calloutRef}
          role={role}
          aria-label={label}
          className={styles.callout}
          data-tour-callout=""
          data-folded={folded || undefined}
          data-in-window={inWindow || undefined}
          data-over-window={aboveWindows || undefined}
          data-placed={placed && !(hideCovered && screen?.covered) ? "" : undefined}
          style={
            placed
              ? { transform: `translate(${placed.place.left}px, ${placed.place.top}px)` }
              : undefined
          }
        >
          {typeof children === "function"
            ? children({ folded, setFolded: (next) => setByHand({ step, folded: next }) })
            : children}
        </div>
      )}
    </>,
    portal,
  );
}
