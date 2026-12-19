import { useLayoutEffect, useRef, useState, type RefObject } from "react";
import { Box } from "@/ds";
import classes from "@/shared/ui/map/MapUI.module.css";
import { InteractiveMapRenderer } from "@/domains/map/components/renderer/InteractiveMapRenderer";
import { useDragScroll } from "@/hooks/useDragScroll";
import { useTabsAndTooltips } from "@/hooks/useTabsAndTooltips";
import { useGameData } from "@/state/useGameContext";
import { useAppStore, useSettingsStore } from "@/state/appStore";
import ZoomControls from "@/shared/ui/map/ZoomControls";
import { useMapContentSize } from "@/domains/map/components/hooks/useMapContentSize";
import { useTilesList } from "@/hooks/useTilesList";
import { shouldHideZoomControls, computeMapZoom } from "@/utils/zoom";
import { isMobileDevice } from "@/utils/isTouchDevice";
import { FloatingMapToolbar } from "@/domains/game-shell/components/FloatingMapToolbar";
import { GameStatePanel } from "@/domains/game-shell/components/GameStatePanel";
import { StrategyCardTable } from "@/domains/game-shell/components/StrategyCardTable/StrategyCardTable";
import { KeyMomentStage, PhaseSweep } from "@/domains/game-shell/components/KeyMoments";
import { useMapTooltips } from "@/domains/map/components/hooks/useMapTooltips";
import { getMapLayoutConfig } from "@/domains/map/components/mapLayout";
import { useMapKeyboardShortcuts } from "@/domains/map/components/hooks/useMapKeyboardShortcuts";
import { useWheelZoom } from "@/domains/map/components/hooks/useWheelZoom";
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
import { TABLE_SCROLLER_ATTR, useTableNav } from "@/domains/navigation/tableNav";
import { useTableView, useTableViewObserver } from "@/domains/navigation/useTableView";
import { SeatBar } from "@/domains/navigation/SeatBar";
import { useCleanView } from "@/domains/navigation/cleanView";
import { UI_SCALE_EVENT } from "@/utils/layoutViewport";
import {
  activityRailWidth,
  fitBoardScrollLeft,
  fitBoardWidth,
  mapBand,
} from "@/state/activityRail";
import {
  FULLSCREEN_OVERLAY_SELECTOR,
  useDomPresence,
} from "@/hooks/useDecisionZone";

/** DESIGN.md's stated gap between the board's outermost paint and the chrome. */
const BOARD_CLEARANCE = 20;

type ContentSize = ReturnType<typeof useMapContentSize>;

/**
 * Scaled board extents and margins. Only the overflow this game's coordinates
 * can paint is reserved: stat tiles can sit outside the tile grid, and the
 * wrapper's own 0..unscaledWidth box has asymmetric empty padding around the
 * actual tiles. Centering against the painted bounds [bounds.left, bounds.right]
 * puts the visual board in the middle of the viewport when it fits, and keeps
 * its leftmost painted edge at BOARD_CLEARANCE when it overflows.
 */
export function boardGeometry(
  contentSize: ContentSize,
  unscaledWidth: number,
  zoom: number,
  painted: ContentSize["bounds"] = contentSize.bounds,
  activityInset = 0,
) {
  const { bleed } = contentSize;
  const width = unscaledWidth * zoom;
  const paintedLeft = painted.left * zoom;
  const paintedRight = painted.right * zoom;
  const paintedSpan = painted.right - painted.left;
  const marginTop = Math.max(bleed.top, -painted.top) * zoom + BOARD_CLEARANCE;
  const bleedBottom = bleed.bottom * zoom;
  const centredMargin =
    activityInset > 0
      ? `calc((100% - ${activityInset}px - ${paintedLeft + paintedRight}px) / 2)`
      : `calc((100% - ${paintedLeft + paintedRight}px) / 2)`;
  return {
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
      /* Centre inside the band left of the Activity glass, not under it. */
      marginLeft: `max(${BOARD_CLEARANCE - paintedLeft}px, ${centredMargin})`,
      marginRight: "auto",
    },
  };
}

/** Layout-px width of the open Activity glass (`--activity-w`), tracked reactively. */
function useActivityInset(): number {
  const opened = useAppStore((state) => state.activityPanelOpen);
  // A fullscreen overlay zeroes --activity-w in CSS; re-measure when one mounts/unmounts.
  const fullscreenOpen = useDomPresence(FULLSCREEN_OVERLAY_SELECTOR);
  const [inset, setInset] = useState(0);
  useLayoutEffect(() => {
    const measure = () => setInset(opened ? activityRailWidth() : 0);
    measure();
    window.addEventListener("resize", measure);
    window.addEventListener(UI_SCALE_EVENT, measure);
    return () => {
      window.removeEventListener("resize", measure);
      window.removeEventListener(UI_SCALE_EVENT, measure);
    };
  }, [opened, fullscreenOpen]);
  return inset;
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
  const handleZoomFitToWidth = useAppStore(
    (state) => state.handleZoomFitToWidth,
  );
  const settings = useSettingsStore((state) => state.settings);
  const handlers = useSettingsStore((state) => state.handlers);

  const mapLayout = getMapLayoutConfig("pannable");
  const contentSize = useMapContentSize("pannable");
  const zoom = computeMapZoom(storeZoom, contentSize.width + 150);
  const activityInset = useActivityInset();
  /* The board is painted upright; a viewer-specific turn only moves tile
     positions inside it (Display settings → `GameData.boardTurns`), so the box
     reserved for scrolling is the painted one. */
  const board = boardGeometry(
    contentSize,
    contentSize.width + mapLayout.mapWidthExtra,
    zoom,
    contentSize.bounds,
    activityInset,
  );
  const hideZoomControls = shouldHideZoomControls();
  const mapContainerRef = useRef<HTMLDivElement>(null);

  /*
   * Fit the board to the viewport and put it back under the player's eyes.
   *
   * Zoom snaps to the existing ladder rather than taking the raw ratio: the +/-
   * buttons step by index, so an off-ladder value would make the next press jump.
   * Centring runs on the next frame because the fit changes the scroller's
   * content width first.
   */
  const handleFitBoard = () => {
    const area = mapContainerRef.current;
    if (!area) return;
    const band = mapBand(area.clientWidth, activityRailWidth());
    const fitZoom = handleZoomFitToWidth(
      board.paintedWidth,
      fitBoardWidth(band, BOARD_CLEARANCE),
    );
    requestAnimationFrame(() => {
      area.scrollTo({
        left: fitBoardScrollLeft(band, board.paintedWidth, fitZoom, BOARD_CLEARANCE),
        top: 0,
        behavior: "smooth",
      });
    });
  };

  // Board or player areas on screen (the phone layout keeps its own panels).
  const topRef = useRef<HTMLDivElement>(null);
  const deckRef = useRef<HTMLDivElement>(null);
  useTableViewObserver(mapContainerRef, topRef, deckRef, !isMobile);
  const inAreas = useTableView() === "areas";
  // A visit by key or click, not the board's foot reached by scrolling or zooming out.
  const visiting = useTableNav((s) => s.spot !== null) && inAreas;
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
      {inAreas && <SeatBar />}
      <Box className={classes.gameStateOverlay} data-slot-frame="game-state" data-aside={inAreas || undefined}>
        <GameStatePanel />
        {/* Card_Table_View — nakładka „na stole" obok panelu; sama pilnuje
            gatingu fazy (render tylko w fazie strategii). Zadanie 9.1/9.2. */}
        <StrategyCardTable />
      </Box>
      {!isMobile && (
        <Box style={{ display: "contents" }} data-chrome>
          <ReplayAutoScroll mapContainerRef={mapContainerRef} />
          <FloatingMapToolbar
            gameId={gameId}
            rightOffset="calc(var(--activity-w, 0px) + 16px)"
            renderControls={
              // The zoom is the board's: on a visit only the log and the sound stay.
              hideZoomControls || visiting
                ? undefined
                : (eventsButton) => (
                    <ZoomControls
                      zoomClass=""
                      hideFitToScreen
                      onFitBoard={handleFitBoard}
                      trailing={eventsButton}
                    />
                  )
            }
          />
        </Box>
      )}

      <Box
        ref={mapContainerRef}
        className={`dragscroll ${classes.mapArea}`}
        {...{ [TABLE_SCROLLER_ATTR]: "" }}
        {...tutorialTarget(TUTORIAL_TARGETS.map)}
        style={{ width: "100%" }}
      >
        <div ref={topRef} className={classes.mapTop} aria-hidden="true" />
        {isMobile && !hideZoomControls && (
          <div
            className={classes.zoomControlsDynamic}
            style={{ right: "16px" }}
          >
            <ZoomControls
              zoomClass=""
              hideFitToScreen
              onFitBoard={handleFitBoard}
            />
          </div>
        )}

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
            tooltipUnit={tooltipUnit}
            tooltipPlanet={tooltipPlanet}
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

      {/* Sterowanie turą — ODDZIELNE od ręki (lewy dolny róg, też przypięte).
          Karta strategii jako obrazek (Play na hover) + Pass / End turn /
          Next phase. Sam gatuje widoczność po fazie / aktywnym graczu. */}
      <TurnControls />

      {/* Read-only watch (T-0475): "Spectating · Leave" pill; null for seated players. */}
      <SpectatorPill />

      {/* Panel fazy statusu (RULES.md 41): 8 kroków, punktowanie celów i rozdział
          żetonów dowodzenia. Sam gatuje widoczność po fazie i stanie statusu. */}
      <StatusPhasePanel />

      {/* Tactical Action Window (bottom left) - guided wizard through the action's steps
          (move -> cannon -> combat -> invasion -> production); only during a tactical action. */}
      <TacticalActionWindow />
      {/* Activation confirmation bubble (T-0579): mounted once, reads the store ask. */}
      <ActivationConfirm gameId={gameId} />
      {/* Space Cannon Offense for the OTHER seats (network game): fire / wait / cover hits. */}
      <SpaceCannonResponseWindow />
    </Box>
  );
}
