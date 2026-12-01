import { useMemo } from "react";
import {
  calculateStatTilePositions,
  fractureYOffset,
  latticePivot,
} from "@/entities/geometry/tilePositioning";
import { useViewerSeatFor } from "@/hooks/useViewerSeat";
import { useSettingsStore } from "@/state/appStore";
import type { PlayerData } from "@/entities/data/types";
import { seatAnchorFromTiles, seatTurns } from "./boardRotation";

/**
 * Viewer-board rotation from the Display settings (`rotateBoardToSeat`).
 *
 * Whole 60° steps turn the whole board about the home system, so the viewer's
 * own seat lands on the requested screen edge while the tiles stay upright.
 * Returns the number of clockwise turns (0…5); `0` means "draw the board as the
 * map data says": the setting is off, the viewer has no seat (spectator, deck
 * game) or the seat is already in place.
 *
 * It works on the raw seats, not on `GameData`: the built tile positions are
 * what this value turns, so it cannot read them back.
 */
export function useBoardTurns(
  players: PlayerData[] | undefined,
  statTilePositions: Record<string, string[]> | undefined,
  ringCount: number | undefined,
  tilePositions: string[] | undefined,
): number {
  const enabled = useSettingsStore((state) => state.settings.rotateBoardToSeat);
  const side = useSettingsStore((state) => state.settings.seatRotationSide);
  const seat = useViewerSeatFor(players ?? []);
  const seatFaction = seat?.faction;

  return useMemo(() => {
    if (!enabled || !seatFaction) return 0;
    const positions = statTilePositions?.[seatFaction];
    if (!positions?.length) return 0;
    const anchor = seatAnchorFromTiles(
      calculateStatTilePositions(positions, ringCount, tilePositions),
    );
    if (!anchor) return 0;
    const pivot = latticePivot(ringCount, fractureYOffset(tilePositions));
    return seatTurns(pivot, anchor, side);
  }, [enabled, side, seatFaction, statTilePositions, ringCount, tilePositions]);
}
