import { createContext, useContext, type ReactNode } from "react";
import type { BoardRotation } from "./boardRotation";

/**
 * The board transform currently applied to the painted board, for the UI that
 * lives on top of it.
 *
 * Only the drawn board turns; interactive chrome anchored to a tile (unit
 * picker, player-area text) counters the angle so buttons and names stay
 * upright while still sitting next to the system they belong to.
 */
const BoardRotationContext = createContext<BoardRotation | null>(null);

export function BoardRotationProvider({
  rotation,
  children,
}: {
  rotation: BoardRotation | null;
  children: ReactNode;
}) {
  return (
    <BoardRotationContext.Provider value={rotation}>
      {children}
    </BoardRotationContext.Provider>
  );
}

/** Angle a board-anchored overlay must add to stay upright; 0 when unrotated. */
export function useBoardCounterRotation(): number {
  const rotation = useContext(BoardRotationContext);
  return rotation ? -rotation.angleDeg : 0;
}
