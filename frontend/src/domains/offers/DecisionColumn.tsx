import {
  useLayoutEffect,
  useState,
  type CSSProperties,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from "react";
import { IconChevronDown, IconChevronUp, IconGripHorizontal, IconMinus } from "@tabler/icons-react";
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
 * The DecisionCenter column (presentational): a drag bar, then the REQUIRED section (engine
 * offers waiting for my answer, trading-table invites addressed to me) expanded at the top, then
 * a compact, collapsible OPTIONAL section (reaction windows, "Available now", timing windows,
 * "Ready" chips) whose rows start collapsed. Nothing pending = the column is not rendered at all
 * (``hidden``: no idle box over the map, nothing stale for screen readers).
 */
export function DecisionColumn({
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
  const requiredCount = useChildCount(requiredNode);
  const optionalCount = useChildCount(optionalNode);
  const [optionalOpen, setOptionalOpen] = useState(true);
  const empty = requiredCount + optionalCount === 0;
  return (
    <div
      className={styles.stack}
      aria-label="Decisions"
      role="region"
      hidden={empty}
      data-inline={inline || undefined}
      data-docked={docked || undefined}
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
          {onMinimize && (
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
      <div className={styles.body}>
        <div
          ref={setRequiredNode}
          className={styles.section}
          role="group"
          aria-label="Required decisions"
          hidden={requiredCount === 0}
        >
          {required}
        </div>
        <section
          className={styles.optional}
          aria-label="Optional decisions"
          hidden={optionalCount === 0}
        >
          <button
            type="button"
            className={styles.optionalHead}
            aria-expanded={optionalOpen}
            onClick={() => setOptionalOpen((open) => !open)}
          >
            <span className={styles.barTitle}>Optional</span>
            <span className={styles.optionalCount}>{optionalCount}</span>
            {optionalOpen ? (
              <IconChevronUp size={13} aria-hidden="true" />
            ) : (
              <IconChevronDown size={13} aria-hidden="true" />
            )}
          </button>
          <div ref={setOptionalNode} className={styles.section} hidden={!optionalOpen}>
            {optional}
          </div>
        </section>
      </div>
    </div>
  );
}
