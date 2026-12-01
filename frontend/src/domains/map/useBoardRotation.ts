import { useMemo } from "react";
import { calculateStatTilePositions } from "@/entities/geometry/tilePositioning";
import { useViewerSeat } from "@/hooks/useViewerSeat";
import { useGameData } from "@/state/useGameContext";
import { useSettingsStore } from "@/state/appStore";
import {
  boardCenter,
  rotationAngleToSide,
  seatAnchorFromTiles,
  type BoardBounds,
  type BoardRotation,
} from "./boardRotation";

/**
 * Viewer-board rotation from the Display settings (`rotateBoardToSeat`).
 *
 * The pivot is the centre of the painted board and the angle aims the viewer's
 * own seat at the requested screen edge. `null` means "draw the board as the
 * map data says": the setting is off, the viewer has no seat (spectator, deck
 * game) or the seat is already in place.
 */
export function useBoardRotation(bounds: BoardBounds): BoardRotation | null {
  const enabled = useSettingsStore((state) => state.settings.rotateBoardToSeat);
  const side = useSettingsStore((state) => state.settings.seatRotationSide);
  const seat = useViewerSeat();
  const gameData = useGameData();

  const left = bounds.left;
  const top = bounds.top;
  const right = bounds.right;
  const bottom = bounds.bottom;
  const seatKey = seat?.faction;
  const ringCount = gameData?.ringCount;
  const tilePositions = gameData?.tilePositions;
  const statPositions = seatKey
    ? gameData?.statTilePositions?.[seatKey]
    : undefined;

  return useMemo(() => {
    if (!enabled || !statPositions?.length || !seatKey) return null;
    const statTiles = calculateStatTilePositions(
      statPositions,
      ringCount,
      tilePositions,
    );
    const anchor = seatAnchorFromTiles(statTiles);
    if (!anchor) return null;
    const center = boardCenter({ left, top, right, bottom });
    const angleDeg = rotationAngleToSide(center, anchor, side);
    return Math.abs(angleDeg) < 0.5 ? null : { angleDeg, center };
  }, [
    enabled,
    left,
    top,
    right,
    bottom,
    seatKey,
    side,
    ringCount,
    tilePositions,
    statPositions,
  ]);
}
