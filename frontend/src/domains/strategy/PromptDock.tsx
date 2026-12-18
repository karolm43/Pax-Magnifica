import { useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { IconArrowsMaximize } from "@tabler/icons-react";
import { WindowControlsHost } from "@/ds";
import type { Tile } from "@/entities/game/types";
import { useAppStore, type MapPick } from "@/state/appStore";
import { useGameData } from "@/state/useGameContext";
import { DraggablePill } from "@/shared/ui/DraggablePill";
import { MinimizeButton, WaitingWindows, useWindowStack } from "@/shared/ui/AppModal";
import { focusFirstFocusable, pillStorageKey } from "@/shared/ui/PillTray";
import modalStyles from "@/shared/ui/AppModal.module.css";
import {
  clientRectToLayoutRect,
  layoutViewportSize,
} from "@/utils/layoutViewport";
import styles from "./StrategyPrompt.module.css";

/** Where the dock sits: top centre (default) or stepped aside to a side edge (T-0497). */
export type DockSide = "top" | "left" | "right";
type Box = { left: number; top: number; right: number; bottom: number };

/** Same 16 px edge gap as the dock's `calc(100vw - 32px)` width cap. */
const EDGE = 16;
const SIDE_WIDTH_FALLBACK = 460;

/** Tile positions the active map pick asks for: its systems plus every tile holding a picked planet. */
export function pickPositions(
  pick: Pick<MapPick, "systems" | "planets"> | null,
  tiles: Record<string, Pick<Tile, "planets">> | undefined,
): string[] {
  if (!pick) return [];
  const positions = new Set(pick.systems);
  if (pick.planets.length > 0 && tiles) {
    const wanted = new Set(pick.planets);
    for (const [position, tile] of Object.entries(tiles)) {
      if (Object.keys(tile.planets ?? {}).some((p) => wanted.has(p))) positions.add(position);
    }
  }
  return [...positions].sort();
}

const intersects = (a: Box, b: Box) =>
  a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;

/**
 * PT-14: the dock stays at the top centre unless that rectangle covers a pick target; then it
 * steps to the side edge whose dock-wide band holds fewer targets (tie: away from the covered
 * ones). `dock` is always the TOP rectangle, so a stepped-aside dock does not flip back and forth.
 */
export function dockSideFor(dock: Box, targets: Box[], viewportWidth: number, sideWidth: number): DockSide {
  const covered = targets.filter((t) => intersects(dock, t));
  if (covered.length === 0) return "top";
  const inBand = (left: number, right: number) =>
    targets.filter((t) => t.right > left && t.left < right).length;
  const leftCount = inBand(EDGE, EDGE + sideWidth);
  const rightCount = inBand(viewportWidth - EDGE - sideWidth, viewportWidth - EDGE);
  if (leftCount !== rightCount) return leftCount < rightCount ? "left" : "right";
  const centre = covered.reduce((sum, t) => sum + (t.left + t.right) / 2, 0) / covered.length;
  return centre < viewportWidth / 2 ? "right" : "left";
}

/**
 * Screen box of a map tile: only its visual (`[data-map-tile-visual]`, the hex image in
 * `MapTile`). The `#tile-<position>` wrapper and its `tileContainer` are 0x0 anchors, and the
 * wrapper can also hold transient overlays (the tile context menu) that must not widen the box.
 * `null` when the tile has no laid-out visual.
 */
export function tileBox(el: Element): Box | null {
  const visual = el.matches?.('[data-map-tile-visual="true"]')
    ? el
    : el.querySelector('[data-map-tile-visual="true"]');
  if (!visual) return null;
  const r = visual.getBoundingClientRect();
  if (!(r.width > 0 && r.height > 0)) return null;
  // Layout px (T-0703): every box `dockSideFor` compares lives in layout space.
  const layout = clientRectToLayoutRect(r);
  return { left: layout.left, top: layout.top, right: layout.right, bottom: layout.bottom };
}

/**
 * The main map scroller (`PannableMapView`: the `.dragscroll` area carrying
 * `data-table-scroller`). Tile lookups are scoped to it: an embedded `MapTile` (e.g. in
 * `SystemDossier`) sets the same `tile-<position>` id, so a document-wide lookup would
 * depend on which duplicate comes first.
 */
function mapScroller(): HTMLElement | null {
  return document.querySelector<HTMLElement>("[data-table-scroller]");
}

/** Width of a stepped-aside dock: `--decision-w`, capped like the CSS rule. */
function sideWidth(): number {
  const raw = getComputedStyle(document.documentElement).getPropertyValue("--decision-w");
  const value = Number.parseFloat(raw);
  return Math.min(Number.isFinite(value) && value > 0 ? value : SIDE_WIDTH_FALLBACK, layoutViewportSize().width - 2 * EDGE);
}

/**
 * Keeps the dock off the active map pick's targets (PT-14, Construction's top seat): measures the
 * top-centre rectangle against the target tiles (`#tile-<position>`, owned by `MapTile`) when the
 * pick changes, on resize, when the map area resizes, and while the map pans / zooms. Panning the
 * map is scrolling its `.dragscroll` area, so a `scroll` on that scroller (plus a ResizeObserver
 * on it) is the pan signal; pointer-up and wheel stay for the drag end and the zoom gesture.
 */
export function useDockSide(shown: boolean, hand?: HTMLElement | null) {
  const ref = useRef<HTMLDivElement>(null);
  const topRect = useRef<Box | null>(null);
  const [side, setSide] = useState<DockSide>("top");
  const pick = useAppStore((s) => s.mapPick) ?? null;
  const tiles = useGameData()?.tiles;
  const positions = useMemo(() => pickPositions(pick, tiles), [pick, tiles]);
  const key = positions.join("|");

  useLayoutEffect(() => {
    if (!shown || positions.length === 0) {
      setSide("top");
      return;
    }
    let frame = 0;
    const measure = () => {
      const el = hand ?? ref.current;
      if (!el) return;
      // Always measure against a fresh TOP rectangle, even while stepped aside: drop the side
      // attribute for this synchronous measurement (no paint in between), then restore it if the
      // decision keeps the dock aside. React reconciles the attribute from `side` afterwards.
      const aside = el.getAttribute("data-dock-side");
      if (aside) el.removeAttribute("data-dock-side");
      const rect = clientRectToLayoutRect(el.getBoundingClientRect());
      // The folded hand unmounts its cards. Test the expanded footprint until the
      // target moves away, otherwise every fold immediately undoes itself.
      topRect.current = hand && !hand.hasAttribute("data-open") && topRect.current
        ? { left: rect.left, right: rect.right, bottom: rect.bottom,
            top: rect.bottom - (topRect.current.bottom - topRect.current.top) }
        : rect;
      const dock = topRect.current;
      if (!dock) return;
      const root = mapScroller();
      const targets = positions
        .map((p) => {
          const tileEl = root?.querySelector(`[id="tile-${p}"]`);
          return tileEl ? tileBox(tileEl) : null;
        })
        .filter((b): b is Box => b != null);
      const next = dockSideFor(dock, targets, layoutViewportSize().width, sideWidth());
      if (!hand && next !== "top") el.setAttribute("data-dock-side", next);
      setSide(next);
    };
    const schedule = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(measure);
    };
    const scroller = mapScroller();
    // Pan = scrolling the map area. The document capture listener also catches a scroller
    // that mounted after this effect ran; the ResizeObserver covers the area resizing
    // without a window resize (panels opening/closing beside it).
    const onScroll = (event: Event) => {
      const current = mapScroller();
      if (current && event.target instanceof Node && current.contains(event.target)) schedule();
    };
    const observer =
      scroller && typeof ResizeObserver !== "undefined" ? new ResizeObserver(() => schedule()) : null;
    if (observer && scroller) observer.observe(scroller);
    if (observer && hand) observer.observe(hand);
    measure();
    window.addEventListener("resize", schedule);
    window.addEventListener("pointerup", schedule);
    window.addEventListener("wheel", schedule, { passive: true });
    scroller?.addEventListener("scroll", schedule, { passive: true });
    document.addEventListener("scroll", onScroll, { capture: true, passive: true });
    return () => {
      cancelAnimationFrame(frame);
      observer?.disconnect();
      window.removeEventListener("resize", schedule);
      window.removeEventListener("pointerup", schedule);
      window.removeEventListener("wheel", schedule);
      scroller?.removeEventListener("scroll", schedule);
      document.removeEventListener("scroll", onScroll, { capture: true });
    };
    // `positions` is keyed by `key` (a fresh array on every pick update).
  }, [shown, key, hand]);

  return { ref, side };
}

/**
 * Nieblokujący dok kroku karty strategii - u GÓRY ekranu, mapa pod nim zostaje klikalna
 * (wybór systemu / planety, akcja taktyczna). Można go zminimalizować do pastylki, jak
 * okna ``AppModal minimizable``. Przycisk „−” stoi w nagłówku karty (PromptShell ->
 * ``WindowControls``), jak w oknie modalnym; bez takiego nagłówka - w wąskim pasku nad treścią.
 *
 * The dock is a member of the floating window stack (T-0456, same stack as `AppModal`): a newer
 * decision window (fleet pool...) opens in front, the dock waits concealed - still mounted, so
 * its picks survive - as its pill and as a named handle in the front window's header, then
 * comes back when that window closes. `data-ds-window` makes the Decisions column yield to it.
 *
 * Minimized by the player (T-0457) it is concealed the same way rather than unmounted, so its
 * picks survive minimizing too; a minimized dock drops `data-ds-window`, so the Decisions column
 * comes back while only the pill (in the shared pill tray) is left.
 *
 * While a map pick is active and the top-centre dock would cover one of its targets, the dock
 * steps aside to a side edge (`data-dock-side`, T-0497 / PT-14), so the planets it asks for stay
 * visible and clickable.
 */
export function PromptDock({ label, children }: { label: string; children: ReactNode }) {
  const [minimized, setMinimized] = useState(false);
  const { waiting, waitingBehind, raise } = useWindowStack(!minimized, label, true);
  const shown = !minimized && !waiting;
  const { ref, side } = useDockSide(shown);
  const minimize = () => setMinimized(true);
  // Restoring from the pill (T-0515): focus the dock's first focusable control once it
  // is shown again - the pill unmounts on restore, which would strand focus on <body>.
  // Only the pill path sets the flag; coming back from waiting behind a newer window
  // must not steal focus.
  const focusOnRestore = useRef(false);
  useLayoutEffect(() => {
    if (shown && focusOnRestore.current) {
      focusOnRestore.current = false;
      if (ref.current) focusFirstFocusable(ref.current);
    }
  }, [shown, ref]);
  const controls = (
    <>
      <WaitingWindows entries={waitingBehind} />
      <MinimizeButton onClick={minimize} />
    </>
  );
  return (
    <>
      <div
        ref={ref}
        className={styles.topDock}
        data-dock-side={side === "top" ? undefined : side}
        role="dialog"
        aria-label={label}
        data-ds-window={minimized ? undefined : ""}
        hidden={minimized || waiting || undefined}
      >
        <WindowControlsHost controls={controls}>
          {(hosted) => (
            <>
              {hosted ? null : <div className={styles.dockBar}>{controls}</div>}
              {children}
            </>
          )}
        </WindowControlsHost>
      </div>
      {minimized || waiting ? (
        <DraggablePill
          tray
          storageKey={pillStorageKey(label)}
          className={modalStyles.pill}
          title="Restore the window"
          onRestore={() => {
            focusOnRestore.current = true;
            setMinimized(false);
            raise();
          }}
        >
          <IconArrowsMaximize size={15} aria-hidden="true" />
          <span>{label}</span>
        </DraggablePill>
      ) : null}
    </>
  );
}
