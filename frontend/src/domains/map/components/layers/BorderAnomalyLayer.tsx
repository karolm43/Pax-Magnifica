import { assetUrl } from "@/shared/assets/resolveAsset";
import type { Tile } from "@/entities/game/types";
import { HEXAGON_EDGE_MIDPOINTS } from "@/entities/geometry/tilePositioning";
import { rotateHexSide } from "@/entities/geometry/latticeRotation";
import classes from "./BorderAnomalyLayer.module.css";

type Props = {
  mapTile: Tile;
  /** 60° lattice turns of the board; board directions move to other screen edges. */
  boardTurns?: number;
};

const BORDER_IMAGES: Record<string, string> = {
  void_tether: "/borders/void_tether.png",
  spatial_tear: "/borders/spatial_tear_border.png",
  asteroid: "/borders/asteroid_border.png",
  gravity_wave: "/borders/gravity_wave_border.png",
  nebula: "/borders/nebula_border.png",
  minefield: "/borders/minefield_border.png",
  core_border: "/borders/core_border.png",
  rim_border: "/borders/rim_border.png",
  yellow: "/borders/yellow.png",
  redorange: "/borders/redorange.png",
};

function getBorderAnomalyImagePath(type: string): string {
  return BORDER_IMAGES[type.toLowerCase()] || "/borders/void_tether.png";
}

export function BorderAnomalyLayer({ mapTile, boardTurns = 0 }: Props) {
  const borderAnomalies = mapTile.borderAnomalies;

  if (!borderAnomalies?.length) return null;

  return (
    <>
      {borderAnomalies.map((anomaly, index) => {
        if (anomaly.direction < 0 || anomaly.direction > 5) return null;

        // Directions run clockwise from N: 0=N, 1=NE, 2=SE, 3=S, 4=SW, 5=NW.
        const direction = rotateHexSide(anomaly.direction, boardTurns);
        const midpoint = HEXAGON_EDGE_MIDPOINTS[direction];
        const rotation = direction * 60;
        const imagePath = getBorderAnomalyImagePath(anomaly.type);

        return (
          <img
            key={`border-anomaly-${mapTile.position}-${anomaly.direction}-${index}`}
            src={assetUrl(imagePath)}
            alt={`${anomaly.type} border anomaly`}
            className={classes.borderAnomaly}
            style={{
              position: "absolute",
              left: `${midpoint.x}px`,
              top: `${midpoint.y}px`,
              transform: `translate(-50%, -50%) rotate(${rotation}deg)`,
              transformOrigin: "center center",
              pointerEvents: "none",
              zIndex: 100,
            }}
          />
        );
      })}
    </>
  );
}
