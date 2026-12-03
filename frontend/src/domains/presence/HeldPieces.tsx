import type { CSSProperties } from "react";
import { getUnitSpriteFrame } from "@/entities/data/renderedSpriteDimensions";
import { CommandCounter } from "@/domains/map/components/CommandCounter";
import { Unit } from "@/shared/ui/Unit";
import type { HeldPiece } from "./heldStore";
import styles from "./HeldPieces.module.css";

/** A held piece is never drawn smaller than this, however far the map is zoomed out. */
export const MIN_HELD_PX = 44;
/** More pieces than this are shown as one sprite per type with a number. */
export const MAX_HELD_SPRITES = 5;
/** Width of the command token image on an unscaled map. */
const TOKEN_PX = 85;
/** Degrees between two neighbours of the fan. */
const FAN_STEP_DEG = 7;

/** Longest side of a piece in the hand at the given map zoom. */
export function heldPiecePx(piece: HeldPiece, scale: number): number {
  const frame = piece.kind === "unit" ? getUnitSpriteFrame(piece.id) : undefined;
  const natural =
    piece.kind === "token" ? TOKEN_PX : frame ? Math.max(frame.width, frame.height) : MIN_HELD_PX;
  return Math.max(MIN_HELD_PX, Math.round(natural * scale));
}

/** What the fan draws: every single piece, or one entry per type once there are too many. */
function fanOf(pieces: HeldPiece[]): { piece: HeldPiece; label: number | null }[] {
  const total = pieces.reduce((n, p) => n + p.count, 0);
  if (total <= MAX_HELD_SPRITES) {
    return pieces.flatMap((piece) =>
      Array.from({ length: piece.count }, () => ({ piece, label: null })),
    );
  }
  return pieces.map((piece) => ({ piece, label: piece.count > 1 ? piece.count : null }));
}

/**
 * Pieces held in a hand: a small fan of the real sprites in the owner's colour. Pure - the caller
 * says whose pieces they are and places the fan (own pointer, another player's cursor).
 */
export function HeldPieces({
  pieces,
  faction,
  colorAlias,
  scale = 0,
}: {
  pieces: HeldPiece[];
  faction: string;
  colorAlias: string;
  /** Map zoom the pieces were picked up at; 0 = the minimum size. */
  scale?: number;
}) {
  const fan = fanOf(pieces);
  const shown = fan.slice(0, MAX_HELD_SPRITES);
  const hidden = fan.slice(MAX_HELD_SPRITES).reduce((n, entry) => n + entry.piece.count, 0);
  const middle = (shown.length - 1) / 2;
  return (
    <div
      className={styles.fan}
      role="group"
      aria-label="Held pieces"
      data-counted={shown.some((entry) => entry.label !== null) || undefined}
    >
      {shown.map(({ piece, label }, index) => {
        const offset = index - middle;
        const style = {
          "--held-px": `${heldPiecePx(piece, scale)}px`,
          "--held-turn": `${offset * FAN_STEP_DEG}deg`,
          "--held-drop": `${Math.abs(offset) * 3}px`,
          zIndex: index + 1,
        } as CSSProperties;
        return (
          <span key={`${piece.kind}-${piece.id}-${index}`} className={styles.piece} style={style}>
            {piece.kind === "unit" ? (
              <Unit
                unitType={piece.id}
                colorAlias={colorAlias}
                faction={faction}
                showFactionTokens={false}
                scaleSprite
              />
            ) : (
              <CommandCounter
                colorAlias={colorAlias}
                faction={faction}
                className={styles.token}
                fluid
              />
            )}
            {label !== null && <span className={styles.count}>{label}</span>}
          </span>
        );
      })}
      {hidden > 0 && <span className={styles.more}>+{hidden}</span>}
    </div>
  );
}
