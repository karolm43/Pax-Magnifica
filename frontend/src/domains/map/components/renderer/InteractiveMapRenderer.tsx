import {
  Profiler,
  type ComponentProps,
  type CSSProperties,
  type ProfilerOnRenderCallback,
} from "react";
import type { GameData, Tile } from "@/entities/game/types";
import { recordPerformanceMeasure } from "@/utils/performanceMarks";
import { MapRenderLayer } from "./MapRenderLayer";
import {
  getMapContainerOffset,
  getMapScaleStyle,
  type MapLayoutConfig,
} from "../mapLayout";
import { boardTransform, type BoardRotation } from "@/domains/map/boardRotation";

type Dimensions = {
  width: number;
  height: number;
};

/**
 * Board transform with the viewer's seat at the chosen screen edge. Rotation is
 * about the board centre in unscaled coordinates, so the pivot stays put while
 * the scale keeps the same origin the unrotated board uses (top left).
 */
function rotationStyle(
  rotation: BoardRotation,
  zoom: number,
  isFirefox: boolean,
): CSSProperties {
  const transform = boardTransform(rotation.center, rotation.angleDeg, zoom);
  return isFirefox
    ? { MozTransform: transform, MozTransformOrigin: "0 0" }
    : { transform, transformOrigin: "0 0" };
}

const recordInteractiveMapRender: ProfilerOnRenderCallback = (
  id,
  phase,
  actualDuration,
  baseDuration,
  startTime,
  commitTime,
) => {
  recordPerformanceMeasure(
    "ti4.reactProfiler.InteractiveMapRenderer",
    startTime,
    commitTime,
    {
      id,
      phase,
      actualDuration,
      baseDuration,
      startTime,
      commitTime,
    },
  );
};

type InteractiveMapRendererProps = {
  mapLayoutConfig: MapLayoutConfig;
  zoom: number;
  isFirefox: boolean;
  contentSize: Dimensions;
  layoutWidthOverride?: number;
  layoutHeightOverride?: number;
  widthOverride?: number;
  heightOverride?: number;
  styleOverrides?: CSSProperties;
  gameData: GameData | undefined;
  tilesList: Tile[];
  onUnitMouseOver: (
    faction: string,
    unitId: string,
    x: number,
    y: number,
  ) => void;
  onUnitMouseLeave: () => void;
  onUnitSelect: (faction: string) => void;
  onPlanetMouseEnter: (planetId: string, x: number, y: number) => void;
  onPlanetMouseLeave: () => void;
  tooltipUnit: ComponentProps<typeof MapRenderLayer>["tooltipUnit"];
  tooltipPlanet: ComponentProps<typeof MapRenderLayer>["tooltipPlanet"];
  boardRotation?: ComponentProps<typeof MapRenderLayer>["boardRotation"];
};

export function InteractiveMapRenderer({
  mapLayoutConfig,
  zoom,
  isFirefox,
  contentSize,
  layoutWidthOverride,
  layoutHeightOverride,
  widthOverride,
  heightOverride,
  styleOverrides,
  gameData,
  tilesList,
  onUnitMouseOver,
  onUnitMouseLeave,
  onUnitSelect,
  onPlanetMouseEnter,
  onPlanetMouseLeave,
  tooltipUnit,
  tooltipPlanet,
  boardRotation,
}: InteractiveMapRendererProps) {
  const { layout } = mapLayoutConfig;
  const hasLayoutOverride =
    typeof layoutWidthOverride === "number" ||
    typeof layoutHeightOverride === "number";
  /* One transform for the whole painted board: the viewer's seat lands at the
     requested screen edge (Display settings), and every layer — tiles, units,
     routes, player areas — turns with it. Without rotation the scale style is
     unchanged. */
  const scaleStyle = boardRotation
    ? rotationStyle(boardRotation, zoom, isFirefox)
    : getMapScaleStyle(mapLayoutConfig, zoom, isFirefox);
  const tileContainerStyle: CSSProperties = {
    ...scaleStyle,
    ...getMapContainerOffset(mapLayoutConfig, zoom),
    width: widthOverride ?? contentSize.width,
    height: heightOverride ?? contentSize.height,
    ...(hasLayoutOverride ? {} : styleOverrides),
  };

  const renderLayer = (
    <MapRenderLayer
      gameData={gameData}
      tilesList={tilesList}
      contentSize={contentSize}
      tileContainerStyle={tileContainerStyle}
      onUnitMouseOver={onUnitMouseOver}
      onUnitMouseLeave={onUnitMouseLeave}
      onUnitSelect={onUnitSelect}
      onPlanetMouseEnter={onPlanetMouseEnter}
      onPlanetMouseLeave={onPlanetMouseLeave}
      tooltipUnit={tooltipUnit}
      tooltipPlanet={tooltipPlanet}
      boardRotation={boardRotation}
      mapLayout={layout}
      mapPadding={mapLayoutConfig.mapPadding}
      mapZoom={zoom}
    />
  );
  const profiledRenderLayer = (
    <Profiler
      id={`InteractiveMapRenderer:${layout}`}
      onRender={recordInteractiveMapRender}
    >
      {renderLayer}
    </Profiler>
  );

  if (!hasLayoutOverride) {
    return profiledRenderLayer;
  }

  return (
    <div
      style={{
        position: "relative",
        width: layoutWidthOverride ?? widthOverride ?? contentSize.width,
        height: layoutHeightOverride ?? heightOverride ?? contentSize.height,
        ...styleOverrides,
      }}
    >
      {profiledRenderLayer}
    </div>
  );
}
