import { Box } from "@/ds";
import type { ComponentProps, CSSProperties } from "react";
import { ExpeditionLayer } from "@/domains/map/components/ExpeditionLayer";
import { MapTilesRenderer } from "./MapTilesRenderer";
import { MapUnitDetailsCard } from "@/domains/map/components/tooltips/MapUnitDetailsCard";
import { MapSystemDetailsCard } from "@/domains/map/components/tooltips/MapSystemDetailsCard";
import { MapPlanetDetailsCard } from "@/domains/map/components/tooltips/MapPlanetDetailsCard";
import type { GameData, Tile } from "@/entities/game/types";
import classes from "@/shared/ui/map/MapUI.module.css";
import type { MapLayout } from "../mapLayout";
import { MapUnitTransitionLayer } from "../layers/MapUnitTransitionLayer";
import { EffectMoveLayer, FlightPlanLayer, MoveRouteLayer } from "../layers/MoveRouteLayer";
import { PlayerHands } from "@/domains/presence/PlayerHands";
import { MoveUnitPicker } from "@/domains/movement/MoveUnitPicker";
import { WormholeLinkLayer } from "../layers/WormholeLinkLayer";
import { PickTargetsLayer } from "../layers/PickTargetsLayer";
import { HeroBoardFxLayer } from "../layers/HeroBoardFxLayer";
import { ActionLabelLayer } from "../layers/ActionLabelLayer";
import { BoardEffectsZone, BoardLawsZone } from "@/domains/effects/BoardEffectsZone";
import { isMobileDevice } from "@/utils/isTouchDevice";

type Props = {
  gameData: GameData | undefined;
  tilesList: Tile[];
  contentSize: { width: number; height: number };
  tileContainerStyle: CSSProperties;
  onUnitMouseOver: (faction: string, unitId: string, x: number, y: number) => void;
  onUnitMouseLeave: () => void;
  onUnitSelect: (faction: string) => void;
  onPlanetMouseEnter: (planetId: string, x: number, y: number) => void;
  onPlanetMouseLeave: () => void;
  tooltipUnit: ComponentProps<typeof MapUnitDetailsCard>["tooltipUnit"];
  tooltipPlanet: ComponentProps<typeof MapPlanetDetailsCard>["tooltipPlanet"];
  mapLayout: MapLayout;
  mapPadding: number;
  mapZoom: number;
};

export function MapRenderLayer({
  gameData,
  tilesList,
  contentSize,
  tileContainerStyle,
  onUnitMouseOver,
  onUnitMouseLeave,
  onUnitSelect,
  onPlanetMouseEnter,
  onPlanetMouseLeave,
  tooltipUnit,
  tooltipPlanet,
  mapLayout,
  mapPadding,
  mapZoom,
}: Props) {
  if (!gameData) return null;
  const replayAnimationsEnabled = !isMobileDevice();

  return (
    <>
      <Box className={classes.tileRenderingContainer} style={tileContainerStyle}>
        <MapTilesRenderer
          tiles={tilesList}
          playerData={gameData.playerData}
          statTilePositions={gameData.statTilePositions}
          boardTurns={gameData.boardTurns}
          onUnitMouseOver={onUnitMouseOver}
          onUnitMouseLeave={onUnitMouseLeave}
          onUnitSelect={onUnitSelect}
          onPlanetMouseEnter={onPlanetMouseEnter}
          onPlanetMouseLeave={onPlanetMouseLeave}
        />
        {/* Keyboard path for planet/system picks (audit H6). */}
        <PickTargetsLayer tiles={tilesList} />
        <WormholeLinkLayer tiles={tilesList} contentSize={contentSize} />
        <FlightPlanLayer tiles={tilesList} contentSize={contentSize} />
        <MoveRouteLayer tiles={tilesList} contentSize={contentSize} />
        {/* Unit picker beside the clicked source system (Move Ships step). */}
        <MoveUnitPicker tiles={tilesList} contentSize={contentSize} mapZoom={mapZoom} />
        <EffectMoveLayer tiles={tilesList} contentSize={contentSize} />
        {replayAnimationsEnabled && <MapUnitTransitionLayer />}
        <ExpeditionLayer contentSize={contentSize} />
        {/* Efekt bohatera na planszy po jego scenie (RULES.md 64.4). */}
        <HeroBoardFxLayer tiles={tilesList} contentSize={contentSize} />
        {/* Quiet label beside the system where another player just acted (T-0275). */}
        <ActionLabelLayer tiles={tilesList} contentSize={contentSize} mapZoom={mapZoom} />
        {/* Taca efektów trwałych po prawej, między polami graczy 2 i 3 (RULES.md 54). */}
        <BoardEffectsZone gameData={gameData} tiles={tilesList} />
        {/* Lustrzana taca praw w grze po lewej. */}
        <BoardLawsZone gameData={gameData} tiles={tilesList} />
        {/* Other players' hands in a network game (RULES.md 44.8). */}
        <PlayerHands gameData={gameData} mapZoom={mapZoom} />
      </Box>

      <MapUnitDetailsCard
        tooltipUnit={tooltipUnit}
        mapPadding={mapPadding}
        mapZoom={mapZoom}
        mapLayout={mapLayout}
      />
      {!tooltipPlanet && !tooltipUnit && (
        <MapSystemDetailsCard
          mapPadding={mapPadding}
          mapZoom={mapZoom}
          mapLayout={mapLayout}
        />
      )}
      <MapPlanetDetailsCard
        tooltipPlanet={tooltipPlanet}
        mapPadding={mapPadding}
        mapZoom={mapZoom}
        mapLayout={mapLayout}
      />
    </>
  );
}
