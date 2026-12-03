import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { HeldPieces } from "@/domains/presence/HeldPieces";
import type { HeldPiece } from "@/domains/presence/heldStore";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import styles from "./UnitDragGhost.module.css";

/** Pieces in the player's own hand, at the pointer (screen px). */
export type DragGhost = {
  x: number;
  y: number;
  pieces: HeldPiece[];
  /** Map zoom at the moment the pieces were picked up. */
  scale: number;
  /** Cargo held over a ship that can take it - shows the LOAD tag. */
  loading?: boolean;
  /** The hand has let go and the piece moves by itself to ``x``/``y``. */
  gliding?: boolean;
};

export const MAX_TILT_DEG = 8;
const TILT_PER_PX = 0.5;
/** Without movement for this long the hand levels out again. */
const TILT_REST_MS = 90;

export const tiltFor = (dx: number) =>
  Math.max(-MAX_TILT_DEG, Math.min(MAX_TILT_DEG, dx * TILT_PER_PX));

/**
 * The hand over the board. Rendered through a portal to ``document.body``: the map has
 * ``transform: scale`` (a containing block for ``position: fixed``), so inside the map tree the
 * hand would jump with the zoom. It takes no pointer events, so the drop target under the pointer
 * is still found.
 */
export function UnitDragGhost({
  ghost,
  faction,
  colorAlias,
}: {
  ghost: DragGhost | null;
  faction: string;
  colorAlias: string;
}) {
  const tiltRef = useRef<HTMLDivElement | null>(null);
  const lastX = useRef<number | null>(null);
  const x = ghost?.x ?? null;
  const gliding = ghost?.gliding === true;

  // The hand leans into the movement (no React state: this runs on every pointer move).
  useEffect(() => {
    const dx = x === null || lastX.current === null ? 0 : x - lastX.current;
    lastX.current = x;
    const node = tiltRef.current;
    if (!node) return;
    node.style.transform =
      gliding || prefersReducedMotion() ? "" : `rotate(${tiltFor(dx).toFixed(1)}deg)`;
    const rest = window.setTimeout(() => {
      node.style.transform = "";
    }, TILT_REST_MS);
    return () => window.clearTimeout(rest);
  }, [x, gliding]);

  if (!ghost) return null;
  return createPortal(
    <div
      className={styles.ghost}
      style={{ left: `${ghost.x}px`, top: `${ghost.y}px` }}
      data-loading={ghost.loading || undefined}
      data-gliding={ghost.gliding || undefined}
    >
      <div ref={tiltRef} className={styles.tilt}>
        <HeldPieces
          pieces={ghost.pieces}
          faction={faction}
          colorAlias={colorAlias}
          scale={ghost.scale}
        />
      </div>
      {/* "Put it into the ship": shown over a carrier with capacity. */}
      {ghost.loading && (
        <span className={styles.loadTag}>
          <svg width="10" height="10" viewBox="0 0 24 24" aria-hidden="true">
            <path
              d="M12 5v14M5 12h14"
              stroke="currentColor"
              strokeWidth="3"
              strokeLinecap="round"
              fill="none"
            />
          </svg>
          Load
        </span>
      )}
    </div>,
    document.body,
  );
}
