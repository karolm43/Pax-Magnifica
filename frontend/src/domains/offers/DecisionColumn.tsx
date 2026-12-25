import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useReducer,
  useRef,
  useState,
  type CSSProperties,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from "react";
import { IconChevronDown, IconChevronUp, IconGripHorizontal, IconMinus } from "@tabler/icons-react";
import { DecisionRank, DecisionRows } from "@/shared/ui/DecisionFrame/decisionRows";
import { MoreBelowCue, useMoreBelow } from "@/shared/ui/MoreBelow";
import styles from "./AbilityPrompts.module.css";

/**
 * How many element children `node` has right now (kept live with a MutationObserver). Rows of the
 * column are components that may render nothing (no invite, no open window), so emptiness is
 * read from the DOM instead of being re-derived from every source.
 */
export function useChildCount(node: HTMLElement | null): number {
  const [count, setCount] = useState(0);
  useLayoutEffect(() => {
    if (!node) {
      setCount(0);
      return;
    }
    const update = () => setCount(node.childElementCount);
    update();
    const observer = new MutationObserver(update);
    observer.observe(node, { childList: true });
    return () => observer.disconnect();
  }, [node]);
  return count;
}

/**
 * Another window the column must not cover (T-0435, layout rule 2026-12-09): a ds window
 * (`data-ds-window`: floating or modal), a full-screen overlay, or an expanded decision frame /
 * phase window outside the column. Popovers and tooltips are not windows.
 */
export const OTHER_WINDOW_SELECTOR =
  "[data-ds-window], [data-fullscreen-overlay], [data-decision-zone]:not([data-collapsed])";

/** Order of the rows: reactions (0), then mandatory decisions, trade offers, offers one may decline, the rest. */
export const MANDATORY_RANK = 1;
export const TRADE_RANK = 2;
export const OFFER_RANK = 3;
const OPTIONAL_RANK = 4;

/** Whether a window matching `OTHER_WINDOW_SELECTOR` is open outside `own` (kept live). */
export function useOtherWindowOpen(own: HTMLElement | null, enabled: boolean): boolean {
  const [open, setOpen] = useState(false);
  useLayoutEffect(() => {
    if (!enabled) {
      setOpen(false);
      return;
    }
    const check = () =>
      setOpen(
        [...document.querySelectorAll(OTHER_WINDOW_SELECTOR)].some(
          (el) => !own?.contains(el) && !el.querySelector("[data-bug-report-window]"),
        ),
      );
    check();
    const observer = new MutationObserver(check);
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["data-ds-window", "data-fullscreen-overlay", "data-decision-zone", "data-collapsed"],
    });
    return () => observer.disconnect();
  }, [own, enabled]);
  return open;
}

/**
 * The DecisionCenter column (presentational): a drag bar, the reactions, what the game or another
 * player waits for, then a quiet section of cards and abilities usable now. One decision is open,
 * the others are one-line rows (`decisionRows`). Nothing pending = the column is not drawn at all.
 * While another window is open (``OTHER_WINDOW_SELECTOR``) it shrinks to its bar with a "+N" count
 * (T-0435) - but never while a reaction is live (T-0908): that one stays above every scene.
 */
export function DecisionColumn({
  reactions,
  live = false,
  rowsOnly = false,
  required,
  optional,
  onMinimize,
  onDragStart,
  onDragReset,
  dragging = false,
  hudSlot,
  style,
  inline = false,
  docked = false,
}: {
  /** Sabotage and reaction windows that ask this viewer. */
  reactions?: ReactNode;
  /** A reaction is shown: the column neither folds nor hides. */
  live?: boolean;
  /** The column is here only for the reaction: every other decision waits as a row. */
  rowsOnly?: boolean;
  required: ReactNode;
  optional: ReactNode;
  onMinimize?: () => void;
  onDragStart?: (event: ReactPointerEvent) => void;
  onDragReset?: () => void;
  dragging?: boolean;
  /** HUD slot name (``hooks/useHudMetric.ts``) while the column sits in its default place. */
  hudSlot?: string;
  style?: CSSProperties;
  /** In-flow box (dev gallery) instead of the fixed top-right column. */
  inline?: boolean;
  /** Part of another window (battle centre column): no bar, no place of its own, full width. */
  docked?: boolean;
}) {
  const [requiredNode, setRequiredNode] = useState<HTMLDivElement | null>(null);
  const [optionalNode, setOptionalNode] = useState<HTMLDivElement | null>(null);
  const [reactionsNode, setReactionsNode] = useState<HTMLDivElement | null>(null);
  const reactionCount = useChildCount(reactionsNode);
  const requiredCount = useChildCount(requiredNode);
  const optionalCount = useChildCount(optionalNode);
  const [optionalOpen, setOptionalOpen] = useState(true);
  const [column, setColumn] = useState<HTMLDivElement | null>(null);
  const waiting = reactionCount + requiredCount + optionalCount;
  const empty = waiting === 0;
  // Another window is open: the column shrinks to its bar ("Decisions +N") and does not cover
  // it (T-0435). A click on the bar shows the decisions anyway until that window closes.
  const otherOpen = useOtherWindowOpen(column, !docked && !inline && !empty);
  const [peek, setPeek] = useState(false);
  useLayoutEffect(() => {
    if (!otherOpen) setPeek(false);
  }, [otherOpen]);
  const yields = otherOpen && !peek;
  const collapsed = yields && !live;
  // The body scrolls inside the column's free slot (above the turn panel); a card cut at its lower
  // edge gets the shared "More below" cue in a row of its own under the body, so it never covers
  // the sticky Skip / Use footer of that card (T-0496, finding E).
  const bodyRef = useRef<HTMLDivElement | null>(null);
  const [body, setBody] = useState<HTMLDivElement | null>(null);
  const bindBody = useCallback((el: HTMLDivElement | null) => {
    bodyRef.current = el;
    setBody(el);
  }, []);
  const [moreBelow, scrollOn] = useMoreBelow(bodyRef);
  useContentResize(body, !docked && !inline);
  const showCue = moreBelow && !collapsed && !docked && !inline;
  return (
    <div
      ref={setColumn}
      className={styles.stack}
      aria-label="Decisions"
      role="region"
      hidden={empty}
      data-inline={inline || undefined}
      data-docked={docked || undefined}
      data-collapsed={collapsed || undefined}
      data-live={live || undefined}
      data-window-slot={docked || inline ? undefined : "decisions-column"}
      data-draggable-panel={!docked || undefined}
      data-dragging={dragging || undefined}
      data-hud-slot={hudSlot}
      style={style}
    >
      {!docked && (
        <div
          className={styles.bar}
          onPointerDown={onDragStart}
          onDoubleClick={onDragReset}
          title="Drag to move · double-click resets position"
        >
          <span className={styles.barGrip}>
            <IconGripHorizontal size={14} aria-hidden="true" />
            <span className={styles.barTitle}>Decisions</span>
          </span>
          {collapsed && (
            <button
              type="button"
              className={styles.expandBtn}
              data-no-drag
              aria-expanded={false}
              aria-label={`Show decisions (${waiting} waiting)`}
              title="Another window is open. Show the decisions anyway"
              onClick={() => setPeek(true)}
            >
              <span className={styles.pillCount} data-required={requiredCount > 0 || undefined}>
                +{waiting}
              </span>
              <IconChevronDown size={14} aria-hidden="true" />
            </button>
          )}
          {onMinimize && !collapsed && !live && (
            <button
              type="button"
              className={styles.iconBtn}
              data-no-drag
              onClick={onMinimize}
              aria-label="Minimize decisions to see the board"
              title="Minimize to see the board"
            >
              <IconMinus size={14} aria-hidden="true" />
            </button>
          )}
        </div>
      )}
      <DecisionRows autoOpen={!yields && !rowsOnly}>
      <div ref={bindBody} className={styles.body} hidden={collapsed}>
        <div ref={setReactionsNode} className={styles.section} hidden={reactionCount === 0}>
          {reactions}
        </div>
        <div
          ref={setRequiredNode}
          className={styles.section}
          role="group"
          aria-label="Required decisions"
          hidden={requiredCount === 0}
        >
          {required}
        </div>
        {/* Each window carries its own Required / Optional mark; the heading only folds the ones nobody waits for. */}
        <section
          className={styles.optional}
          aria-label="Optional decisions"
          hidden={optionalCount === 0}
        >
          <button
            type="button"
            className={styles.optionalHead}
            aria-expanded={optionalOpen}
            aria-label={`Optional: ${optionalCount} you can use now`}
            onClick={() => setOptionalOpen((open) => !open)}
          >
            <span className={styles.barTitle}>You can also use</span>
            <span className={styles.optionalCount}>{optionalCount}</span>
            {optionalOpen ? (
              <IconChevronUp size={13} aria-hidden="true" />
            ) : (
              <IconChevronDown size={13} aria-hidden="true" />
            )}
          </button>
          <div ref={setOptionalNode} className={styles.section} hidden={!optionalOpen}>
            <DecisionRank value={OPTIONAL_RANK}>{optional}</DecisionRank>
          </div>
        </section>
      </div>
      </DecisionRows>
      {showCue ? <MoreBelowCue onClick={scrollOn} className={styles.cueRow} /> : null}
    </div>
  );
}

/**
 * Re-renders the column when its content changes size without a render of its own (a row
 * expands, a frame grows): the rows are other components, and once the body hits the column's
 * max-height its own box no longer resizes, so `useMoreBelow` would not hear about it.
 */
function useContentResize(body: HTMLElement | null, enabled: boolean) {
  const [, remeasure] = useReducer((n: number) => n + 1, 0);
  useEffect(() => {
    if (!body || !enabled || typeof ResizeObserver === "undefined") return;
    const sizes = new ResizeObserver(() => remeasure());
    const watch = () => {
      sizes.disconnect();
      sizes.observe(body);
      for (const child of Array.from(body.children)) sizes.observe(child);
    };
    watch();
    const children = new MutationObserver(watch);
    children.observe(body, { childList: true });
    return () => {
      sizes.disconnect();
      children.disconnect();
    };
  }, [body, enabled]);
}
