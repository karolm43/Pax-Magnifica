/**
 * Strategy cards "on the table" over the map: an overlay that centres the
 * shared strategy picker (``shared/ui/StrategyCardPicker``) and owns only the
 * window chrome — drag, collapse, placement.
 *
 * The picker itself (pick order, Checks & Balances recipient, cards, next
 * phase) lives in the shared component, so this overlay and the player-tab
 * picker in ``GameStatePanel`` can never drift apart again.
 */
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ReactElement,
} from "react";
import { useParams } from "react-router-dom";
import { useGameState } from "@/api/useGameState";
import { useStrategyCards } from "@/api/useBoardEditor";
import { DEFAULT_GAME_ID } from "@/config";
import { StrategyCardPicker } from "@/shared/ui/StrategyCardPicker";
import { clampDragDelta, layoutDragDelta } from "@/utils/keepOnScreen";
import { clientToLayoutPx } from "@/utils/layoutViewport";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { useCanActAs } from "@/domains/network/useNetworkMe";
import { useTableView } from "@/domains/navigation/useTableView";
import { useDiceGate } from "@/domains/dice/diceGate";
import { useGameData } from "@/state/useGameContext";
import styles from "./StrategyCardTable.module.css";

/**
 * Gating stays here (not in the picker): outside the Strategy Phase the overlay
 * is not mounted at all, so it never covers other phases or in-flight windows.
 */
export function StrategyCardTable(): ReactElement | null {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: gameState } = useGameState(gameId);
  const { data: cards } = useStrategyCards();

  // Collapsed table = compact banner only, so the map stays visible.
  const [minimized, setMinimized] = useState(false);

  // Panel position relative to its centred default (``dx``/``dy`` in px).
  const [offset, setOffset] = useState<{ dx: number; dy: number }>({
    dx: 0,
    dy: 0,
  });
  // Drag bookkeeping lives in a ref so pointermove handlers never go stale.
  const dragRef = useRef<{
    startX: number;
    startY: number;
    baseDx: number;
    baseDy: number;
  } | null>(null);

  // Drag starts on the banner only; clicks on interactive chrome are ignored.
  const onHandlePointerDown = useCallback(
    (e: React.PointerEvent<HTMLDivElement>) => {
      if ((e.target as HTMLElement).closest("button")) return;
      e.preventDefault();
      dragRef.current = {
        startX: e.clientX,
        startY: e.clientY,
        baseDx: offset.dx,
        baseDy: offset.dy,
      };
      // Keep the whole table on screen while dragging.
      const box = e.currentTarget.parentElement?.getBoundingClientRect();

      const onMove = (ev: PointerEvent) => {
        const d = dragRef.current;
        if (!d) return;
        const raw = { dx: ev.clientX - d.startX, dy: ev.clientY - d.startY };
        const step = box ? clampDragDelta(box, raw.dx, raw.dy) : layoutDragDelta(raw.dx, raw.dy);
        setOffset({ dx: d.baseDx + step.dx, dy: d.baseDy + step.dy });
      };
      const onUp = () => {
        dragRef.current = null;
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
      };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    },
    [offset.dx, offset.dy],
  );

  const tableRef = useRef<HTMLDivElement>(null);
  const scenePlaying = useDiceGate((s) => s.scene);
  const tableVisible =
    !scenePlaying && gameState?.phase === "strategy" && Boolean(cards && cards.length > 0);

  // The table changes size (picks, collapse) and the window can shrink: trim the
  // current offset so the table never ends up off screen.
  useEffect(() => {
    const el = tableRef.current;
    if (!tableVisible || !el) return;
    const fit = () => {
      const rect = el.getBoundingClientRect();
      if (rect.width === 0 && rect.height === 0) return;
      const fix = clampDragDelta(rect, 0, 0);
      // Never back up over the top of the slot (the top bar / a reaction banner, T-0496 D): a
      // fan taller than the slot keeps its head visible and lets its empty bottom padding go.
      const slotTop = el.parentElement?.getBoundingClientRect().top;
      if (slotTop !== undefined)
        fix.dy = Math.max(fix.dy, Math.min(0, clientToLayoutPx(slotTop - rect.top)));
      if (fix.dx === 0 && fix.dy === 0) return;
      setOffset((cur) => ({ dx: cur.dx + fix.dx, dy: cur.dy + fix.dy }));
    };
    fit();
    window.addEventListener("resize", fit);
    const observer =
      typeof ResizeObserver !== "undefined" ? new ResizeObserver(fit) : null;
    observer?.observe(el);
    return () => {
      window.removeEventListener("resize", fit);
      observer?.disconnect();
    };
  }, [tableVisible]);

  // Over the player areas and in the clean view the table stays only for the one who has to pick.
  const inAreas = useTableView() === "areas";
  const canActAs = useCanActAs();
  const picker = useGameData()?.playerData?.find((p) => p.color === gameState?.activePlayer);
  const myPick = canActAs(picker?.discordId);

  if (gameState?.phase !== "strategy") return null;
  if (!cards || cards.length === 0) return null;

  const hidden = scenePlaying || (inAreas && !myPick);

  return (
    // Full-screen wrapper centring the table; it lets events through
    // (``pointer-events: none``) and only the table itself is interactive.
    <div
      className={styles.overlay}
      style={hidden ? { display: "none" } : undefined}
      data-chrome={myPick ? undefined : ""}
    >
      {/*
       * A decision window (T-0496, finding H): the Decisions column yields to it and map
       * tooltips stay off it. Marked on the table box, not the full-screen wrapper, so only the
       * real fan counts as covered. `data-collapsed` while minimized: the bar alone is no window
       * the column has to give way to. Not marked while hidden over the player areas.
       * `data-decision-zone` rather than `data-fullscreen-overlay`: the latter would collapse the
       * hand, hide the notifications and pad the overlay for the dock, none of which fit a fan.
       */}
      <div
        ref={tableRef}
        className={styles.table}
        data-minimized={minimized || undefined}
        data-decision-zone={hidden ? undefined : ""}
        data-collapsed={minimized || undefined}
        role="region"
        aria-label="Strategy Cards on the table"
        {...tutorialTarget(TUTORIAL_TARGETS.strategyCards)}
        style={{
          transform: `translate(${offset.dx}px, ${offset.dy}px)`,
        }}
      >
        <StrategyCardPicker
          layout="fan"
          collapsed={minimized}
          bannerSlot={
            /*
             * Collapse/expand chip in the banner's right corner. Window chrome,
             * so it stays with the overlay rather than the shared picker.
             */
            <button
              type="button"
              className={styles.minimizeBtn}
              aria-expanded={!minimized}
              aria-label={minimized ? "Expand strategy cards" : "Collapse strategy cards"}
              title={minimized ? "Expand strategy cards" : "Collapse strategy cards"}
              // The banner is the drag handle — don't start a drag on this click.
              onPointerDown={(e) => e.stopPropagation()}
              onClick={() => setMinimized((m) => !m)}
            >
              {minimized ? "▢" : "–"}
            </button>
          }
          onBannerPointerDown={onHandlePointerDown}
        />
      </div>
    </div>
  );
}
