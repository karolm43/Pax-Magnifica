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

/**
 * Board position of `faction`'s home system, or null.
 *
 * The engine's home position first: web-data `homePosition` (`PlayerState.home_position`,
 * passed from the viewer seat) - the tile at that board position, whatever planets it
 * currently holds. This is the only faction-agnostic link for Council Keleres seats
 * (`keleresa`/`keleresm`/`keleresx`), whose home tile is a distinct system (e.g. `94new`
 * with `mollprimusk`) and must never be guessed from planet data or a faction table.
 * Fallback (older snapshots without the field, seats built without setup): the tile
 * holding this faction's homeworld planet.
 */
export function homeSystemPosition(
  tiles: Record<string, Tile>,
  faction: string,
  homePosition?: string | null,
): string | null {
  if (homePosition) {
    const home = tiles[homePosition];
    if (home) return home.position;
  }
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
  const viewerHomePosition = viewer?.homePosition;

  // M: centre on the viewing player's home system - the engine's home position
  // when present, else the board tile holding their homeworld planet, as in
  // `jumpToSeatOnBoard` for a faction hex.
  const jumpToMyHome = useCallback(() => {
    if (!viewerFaction || !gameData) return;
    const position = homeSystemPosition(gameData.tiles, viewerFaction, viewerHomePosition);
    if (!position) return;
    const hits = findSearchHits([searchKey("system", position)]);
    const hit = hits.find((h) => h.dataset.searchScope?.startsWith("map")) ?? hits[0];
    if (!hit) return;
    useTableNav.setState({ spot: null, boardPlace: null });
    jumpToSearchHit(hit);
  }, [gameData, viewerFaction, viewerHomePosition]);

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
