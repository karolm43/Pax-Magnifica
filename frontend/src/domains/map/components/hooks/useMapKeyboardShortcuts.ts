import { useCallback } from "react";
import { useKeyboardShortcuts, type KeyboardShortcutsProps } from "@/hooks/useKeyboardShortcuts";
import { useViewerSeat } from "@/hooks/useViewerSeat";
import { useGameData } from "@/state/useGameContext";
import { useAppStore, type SettingsStore } from "@/state/appStore";
import { findSearchHits, jumpToSearchHit } from "@/domains/search/searchHits";
import { searchKey } from "@/domains/search/searchKeys";
import { useTableNav } from "@/domains/navigation/tableNav";
import { getPlanetData } from "@/entities/lookup/planets";
import type { Tile } from "@/entities/game/types";

/** Board position of the tile holding `faction`'s homeworld, or null. */
export function homeSystemPosition(
  tiles: Record<string, Tile>,
  faction: string,
): string | null {
  const tile = Object.values(tiles).find((candidate) =>
    Object.keys(candidate.planets).some(
      (planetId) => getPlanetData(planetId)?.factionHomeworld === faction,
    ),
  );
  return tile?.position ?? null;
}

// Wspólne podpięcie skrótów klawiszowych dla układów mapy.
type ShortcutHandlers = Pick<
  SettingsStore["handlers"],
  | "toggleOverlays"
  | "toggleTechSkipsMode"
  | "toggleAttachmentsMode"
  | "togglePlanetTypesMode"
  | "togglePdsMode"
  | "setKeyboardShortcutsModalOpened"
>;

type UseMapKeyboardShortcutsParams = {
  handlers: ShortcutHandlers;
  handleZoomIn: KeyboardShortcutsProps["handleZoomIn"];
  handleZoomOut: KeyboardShortcutsProps["handleZoomOut"];
  handleZoomFit?: KeyboardShortcutsProps["handleZoomFit"];
};

export function useMapKeyboardShortcuts({
  handlers,
  handleZoomIn,
  handleZoomOut,
  handleZoomFit,
}: UseMapKeyboardShortcutsParams) {
  const { setKeyboardShortcutsModalOpened } = handlers;
  const openShortcutsHelp = useCallback(
    () => setKeyboardShortcutsModalOpened(true),
    [setKeyboardShortcutsModalOpened],
  );
  // Panel / end-turn shortcuts (T-0425) read the app store directly: the
  // panels live there now, and TurnControls registers the end-turn handler.
  const toggleActivityPanel = useAppStore((s) => s.toggleActivityPanel);
  const toggleChat = useAppStore((s) => s.toggleChat);
  const toggleTransaction = useAppStore((s) => s.toggleTransaction);
  const requestEndTurn = useAppStore((s) => s.requestEndTurn);
  const gameData = useGameData();
  const viewer = useViewerSeat();
  const viewerFaction = viewer?.faction;

  // M: centre on the viewing player's home system - the board tile holding
  // their homeworld planet, as in `jumpToSeatOnBoard` for a faction hex.
  const jumpToMyHome = useCallback(() => {
    if (!viewerFaction || !gameData) return;
    const position = homeSystemPosition(gameData.tiles, viewerFaction);
    if (!position) return;
    const hits = findSearchHits([searchKey("system", position)]);
    const hit = hits.find((h) => h.dataset.searchScope?.startsWith("map")) ?? hits[0];
    if (!hit) return;
    useTableNav.setState({ spot: null, boardPlace: null });
    jumpToSearchHit(hit);
  }, [gameData, viewerFaction]);

  useKeyboardShortcuts({
    toggleOverlays: handlers.toggleOverlays,
    toggleTechSkipsMode: handlers.toggleTechSkipsMode,
    toggleAttachmentsMode: handlers.toggleAttachmentsMode,
    togglePlanetTypesMode: handlers.togglePlanetTypesMode,
    togglePdsMode: handlers.togglePdsMode,
    openShortcutsHelp,
    handleZoomIn,
    handleZoomOut,
    handleZoomFit,
    toggleActivityPanel,
    toggleChat,
    toggleTransaction,
    requestEndTurn,
    jumpToMyHome,
  });
}
