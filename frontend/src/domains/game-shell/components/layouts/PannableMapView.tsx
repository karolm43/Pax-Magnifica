import { useLayoutEffect, useRef, type RefObject } from "react";
import { Box } from "@/ds";
import classes from "@/shared/ui/map/MapUI.module.css";
import { InteractiveMapRenderer } from "@/domains/map/components/renderer/InteractiveMapRenderer";
import { useDragScroll } from "@/hooks/useDragScroll";
import { useTabsAndTooltips } from "@/hooks/useTabsAndTooltips";
import { useGameData } from "@/state/useGameContext";
import { useAppStore, useSettingsStore } from "@/state/appStore";
import { useMapContentSize } from "@/domains/map/components/hooks/useMapContentSize";
import { useTilesList } from "@/hooks/useTilesList";
import { shouldHideZoomControls, computeMapZoom } from "@/utils/zoom";
import { isMobileDevice } from "@/utils/isTouchDevice";
import { GameScreen } from "@/domains/game-shell/components/GameScreen/GameScreen";
import { useFitZoom } from "@/domains/game-shell/components/GameScreen/boardFit";
import { GameStatePanel } from "@/domains/game-shell/components/GameStatePanel";
import { StrategyCardTable } from "@/domains/game-shell/components/StrategyCardTable/StrategyCardTable";
import { KeyMomentStage, PhaseSweep } from "@/domains/game-shell/components/KeyMoments";
import { useMapTooltips } from "@/domains/map/components/hooks/useMapTooltips";
import { getMapLayoutConfig } from "@/domains/map/components/mapLayout";
import { useMapKeyboardShortcuts } from "@/domains/map/components/hooks/useMapKeyboardShortcuts";
import { useWheelZoom } from "@/domains/map/components/hooks/useWheelZoom";
import { scrollMiddle, useBoardCentre } from "@/domains/map/components/hooks/useBoardCentre";
import { useTryDecalsToggle } from "@/domains/map/components/hooks/useTryDecalsToggle";
import { useScrollToReplayHighlight } from "@/hooks/useScrollToReplayHighlight";
import { useScrollToPlanet } from "@/hooks/useScrollToPlanet";
import { TryUnitDecalsSidebar } from "../TryUnitDecalsSidebar/TryUnitDecalsSidebar";
import { BottomHandDock } from "@/domains/game-shell/components/BottomHandDock";
import { TurnControls } from "@/domains/game-shell/components/TurnControls";
import { SpectatorPill } from "@/domains/game-shell/components/SpectatorPill";
import { StatusPhasePanel } from "@/domains/game-shell/components/StatusPhasePanel";
import {
  SpaceCannonResponseWindow,
  TacticalActionWindow,
} from "@/domains/game-shell/components/TacticalActionWindow";
import { BoardHud } from "./BoardHud";
import { ActivationConfirm } from "@/domains/map/components/ActivationConfirm";
import { TUTORIAL_TARGETS, tutorialTarget } from "@/domains/tutorial/targets";
import { ChessClockPanel } from "@/domains/clock/ChessClockPanel";
import { TABLE_SCROLLER_ATTR } from "@/domains/navigation/tableNav";
import { useTableView, useTableViewObserver } from "@/domains/navigation/useTableView";
import { SeatBar } from "@/domains/navigation/SeatBar";
import { useCleanView } from "@/domains/navigation/cleanView";
import { TILE_WIDTH } from "@/entities/geometry/tilePositioning";

/** DESIGN.md's stated gap between the board's outermost paint and the chrome. */
const BOARD_CLEARANCE = 20;

type ContentSize = ReturnType<typeof useMapContentSize>;

/**
 * Scaled board extents and margins. Only the overflow this game's coordinates
 * can paint is reserved: stat tiles can sit outside the tile grid, and the
 * wrapper's own 0..unscaledWidth box has asymmetric empty padding around the
 * actual tiles. Centering against the painted bounds [bounds.left, bounds.right]
 * puts the visual board in the middle of the viewport when it fits, and keeps
 * its leftmost painted edge at BOARD_CLEARANCE when it overflows. With `axis` (an unscaled x) that
 * point stands on the middle of the window instead: Mecatol Rex under the bar's command tokens. The
 * scroller then rests on its middle and has `travel` to either side (`useBoardCentre`): enough to pull
 * the farther edge out from under a column at every zoom.
 */
export function boardGeometry(
  contentSize: ContentSize,
  unscaledWidth: number,
  zoom: number,
  painted: ContentSize["bounds"] = contentSize.bounds,
  axis?: number,
) {
  const { bleed } = contentSize;
  const width = unscaledWidth * zoom;
  const paintedLeft = painted.left * zoom;
  const paintedRight = painted.right * zoom;
  const paintedSpan = painted.right - painted.left;
  const marginTop = Math.max(bleed.top, -painted.top) * zoom + BOARD_CLEARANCE;
  const bleedBottom = bleed.bottom * zoom;
  const reach =
    axis === undefined ? 0 : Math.max(axis - painted.left, painted.right - axis, unscaledWidth - axis) * zoom;
  const column = "var(--rc, 0px) + 90px";
  const travel = axis === undefined ? "0px" : `max(${column}, ${reach}px + ${column} - var(--vw-ui) / 2)`;
  return {
    /** How far the board can be moved to the left and to the right of its centred place (CSS length). */
    travel,
    unscaledWidth,
    unscaledHeight: contentSize.height,
    width,
    height: contentSize.height * zoom,
    bleedBottom,
    /** Painted extent across all map and stat tiles. */
    paintedWidth:
      paintedSpan > 0 ? paintedSpan : unscaledWidth + bleed.left + bleed.right,
    margins: {
      /* A turned board can reach above the scroll origin, where scrolling cannot
         follow; that overflow becomes margin above the board. */
      marginTop,
      // Only extend the outer scroll wrapper, never the map transform. The deck
      // follows the bottom bleed and clearance, just below the first screen.
      minHeight: `calc(100% - ${marginTop + bleedBottom + BOARD_CLEARANCE}px)`,
      // From the window, not the scroller: the scrollbar must not push the axis aside.
      marginLeft:
        axis !== undefined
          ? `calc(var(--vw-ui) / 2 - ${axis * zoom}px + ${travel})`
          : `max(${BOARD_CLEARANCE - paintedLeft}px, calc((100% - ${paintedLeft + paintedRight}px) / 2))`,
      marginRight: "auto",
    },
  };
}

function ReplayAutoScroll({
  mapContainerRef,
}: {
  mapContainerRef: RefObject<HTMLDivElement | null>;
}) {
  useScrollToReplayHighlight(mapContainerRef);
  return null;
}

export function PannableMapView({ gameId }: { gameId: string }) {
  const isMobile = isMobileDevice();
  const gameData = useGameData();
  const tilesList = useTilesList(gameData?.tiles);

  useDragScroll();

  const {
    tooltipUnit,
    handleMouseEnter,
    handleMouseLeave,
    handleMouseDown,
  } = useTabsAndTooltips();

  const {
    tooltipPlanet,
    handlePlanetMouseEnter,
    handlePlanetMouseLeave,
    handleUnitMouseEnter,
    handleUnitMouseLeave,
  } = useMapTooltips(handleMouseEnter, handleMouseLeave);

  const storeZoom = useAppStore((state) => state.zoomLevel);
  const handleZoomIn = useAppStore((state) => state.handleZoomIn);
  const handleZoomOut = useAppStore((state) => state.handleZoomOut);
  const handleZoomFit = useAppStore((state) => state.handleZoomFit);
  const setFitZoom = useAppStore((state) => state.setFitZoom);
  const fit = useAppStore((state) => state.zoomFitToScreen);
  // The question at the system has the place beside it; the cards under the pointer wait.
  const asking = useAppStore((state) => state.activationAsk !== null);
  const settings = useSettingsStore((state) => state.settings);
  const handlers = useSettingsStore((state) => state.handlers);

  const mapLayout = getMapLayoutConfig("pannable");
  const contentSize = useMapContentSize("pannable");
  // Fit = the whole board between the bar and the hand (boardFit.ts). The store knows its real value, so + and - go on from there.
  const fitZoom = useFitZoom(contentSize.bounds.bottom - contentSize.bounds.top);
  useLayoutEffect(() => {
    if (!isMobile) setFitZoom(fitZoom);
  }, [isMobile, fitZoom, setFitZoom]);
  const zoom = !isMobile && fit ? fitZoom : computeMapZoom(storeZoom, contentSize.width + 150);
  const mecatol = isMobile ? undefined : tilesList.find((tile) => tile.position === "000");
  /* The board is painted upright; a viewer-specific turn only moves tile
     positions inside it (Display settings → `GameData.boardTurns`), so the box
     reserved for scrolling is the painted one. */
  const board = boardGeometry(
    contentSize,
    contentSize.width + mapLayout.mapWidthExtra,
    zoom,
    contentSize.bounds,
    isMobile
      ? undefined
      : mecatol
        ? mecatol.properties.x + TILE_WIDTH / 2
        : (contentSize.bounds.left + contentSize.bounds.right) / 2,
  );
  const hideZoomControls = shouldHideZoomControls();
  const mapContainerRef = useRef<HTMLDivElement>(null);

  const handleFitBoard = () => {
    handleZoomFit();
    // After the new zoom is laid out: the middle of the scroller is the centred board.
    requestAnimationFrame(() => {
      const area = mapContainerRef.current;
      area?.scrollTo({ left: isMobile ? 0 : scrollMiddle(area), top: 0, behavior: "smooth" });
    });
  };

  // Board or player areas on screen (the phone layout keeps its own panels).
  const topRef = useRef<HTMLDivElement>(null);
  const deckRef = useRef<HTMLDivElement>(null);
  useTableViewObserver(mapContainerRef, topRef, deckRef, !isMobile);
  const inAreas = useTableView() === "areas";
  useCleanView();

  // Klik w kartę planety w polu gracza = skok do tej planety na planszy.
  useScrollToPlanet();

  useMapKeyboardShortcuts({
    handlers,
    handleZoomIn,
    handleZoomOut,
    handleZoomFit: handleFitBoard,
  });

  // Ctrl + kółko / pinch touchpada = zoom mapy wokół kursora (nie zoom strony).
  useWheelZoom({
    containerRef: mapContainerRef,
    zoom,
    onZoomIn: handleZoomIn,
    onZoomOut: handleZoomOut,
    clearance: BOARD_CLEARANCE,
    enabled: !hideZoomControls,
  });
  useBoardCentre(mapContainerRef, zoom, board.travel, !isMobile);

  const { tryDecalsOpened, setTryDecalsOpened } = useTryDecalsToggle();

  return (
    <Box className={`${classes.mapContainer} ${classes.stateDocked}`}>
      {/* Przejścia faz/rund + „Your turn” (RULES.md 64.3) i kluczowe momenty gry dla wszystkich
          (bohater, The Fracture, przełom, Custodians — RULES.md 64.2). Obie warstwy bez wskaźnika. */}
      <PhaseSweep />
      <KeyMomentStage />
      {/* Zegar szachowy graczy (RULES.md 58) — u góry widoku mapy, przesuwalny; sam zwraca
          null, gdy gra jest bez zegara (Ustawienia → Chess clock). */}
      <Box style={{ display: "contents" }} data-chrome>
        <ChessClockPanel gameId={gameId} />
      </Box>
      {/* On the desktop it slides in and out (gameScreen.css), so it stays mounted. */}
      {(inAreas || !isMobile) && <SeatBar />}
      {isMobile ? (
        <Box className={classes.gameStateOverlay} data-slot-frame="game-state" data-aside={inAreas || undefined}>
          <GameStatePanel />
          <StrategyCardTable />
        </Box>
      ) : (
        <>
          <ReplayAutoScroll mapContainerRef={mapContainerRef} />
          <GameScreen gameId={gameId} onFit={handleFitBoard} />
        </>
      )}

      <Box
        ref={mapContainerRef}
        className={`dragscroll ${classes.mapArea}`}
        {...{ [TABLE_SCROLLER_ATTR]: "" }}
        {...tutorialTarget(TUTORIAL_TARGETS.map)}
        style={{ width: "100%" }}
      >
        <div ref={topRef} className={classes.mapTop} aria-hidden="true" />
        {/* The scroller's whole width: the window and the travel to either side. */}
        {!isMobile && <div className={classes.mapTop} style={{ width: `calc(100% + 2 * ${board.travel})` }} aria-hidden="true" />}
        {gameData && (
          <InteractiveMapRenderer
            mapLayoutConfig={mapLayout}
            zoom={zoom}
            isFirefox={settings.isFirefox}
            contentSize={contentSize}
            layoutWidthOverride={board.width}
            layoutHeightOverride={board.height}
            widthOverride={board.unscaledWidth}
            heightOverride={board.unscaledHeight}
            styleOverrides={board.margins}
            gameData={gameData}
            tilesList={tilesList}
            onUnitMouseOver={handleUnitMouseEnter}
            onUnitMouseLeave={handleUnitMouseLeave}
            onUnitSelect={handleMouseDown}
            onPlanetMouseEnter={handlePlanetMouseEnter}
            onPlanetMouseLeave={handlePlanetMouseLeave}
            tooltipUnit={asking ? null : tooltipUnit}
            tooltipPlanet={asking ? null : tooltipPlanet}
          />
        )}

        <BoardHud
          ref={deckRef}
          gameData={gameData}
          bleedBottom={board.bleedBottom}
          isMobile={isMobile}
        />
      </Box>

      <TryUnitDecalsSidebar
        opened={tryDecalsOpened}
        onClose={() => setTryDecalsOpened(false)}
      />

      {/* Pasek ręki aktywnego gracza — PRZYPIĘTY do ekranu (position: fixed),
          nie przewija się z mapą. Styl stołu: karty akcji / sekrety / weksle
          jako wachlarz z podglądem. Sam zwraca null, gdy brak aktywnego gracza. */}
      <BottomHandDock />

      {/* Turn buttons of the phone layout; on the desktop they are the wheel (GameScreen). */}
      {isMobile && <TurnControls />}

      {/* Read-only watch (T-0475): "Spectating · Leave" pill; null for seated players. */}
      <SpectatorPill />

      {/* Panel fazy statusu (RULES.md 41): 8 kroków, punktowanie celów i rozdział
          żetonów dowodzenia. Sam gatuje widoczność po fazie i stanie statusu. */}
      <StatusPhasePanel />

      {/* Tactical Action Window (desktop: in the right column) - guided wizard through the action's steps
          (move -> cannon -> combat -> invasion -> production); only during a tactical action. */}
      <TacticalActionWindow docked={!isMobile} />
      {/* Activation confirmation menu (T-0579, T-0927): mounted once, reads the store ask. */}
      <ActivationConfirm gameId={gameId} />
      {/* Space Cannon Offense for the OTHER seats (network game): fire / wait / cover hits. */}
      <SpaceCannonResponseWindow />
    </Box>
  );
}
