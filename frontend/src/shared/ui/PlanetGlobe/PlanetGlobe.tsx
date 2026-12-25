import type { ReactEventHandler } from "react";
import {
  artStyle,
  globeOutline,
  type PlanetArt,
} from "@/entities/lookup/planetTileArt";
import { fallbackAsset } from "@/shared/assets/resolveAsset";
import { tileArtFallbackUrl } from "@/shared/assets/tileArt";
import { shapeClip } from "./shapeClip";
import styles from "./PlanetGlobe.module.css";

type CutoutProps = {
  art: PlanetArt;
  /** Radius of the globe on screen (px); a planet that is not a sphere fits inside it. */
  globeR: number;
  onLoad?: ReactEventHandler<HTMLImageElement>;
  onError?: ReactEventHandler<HTMLImageElement>;
};

/**
 * A planet cut out of its tile, with its light and shadow: a circle, or its own outline
 * (`planetOutlines.json`). Fills a positioned square of side `2 * globeR`. The class names
 * replace the default look of the two layers (the invasion has its own light).
 */
export function PlanetCutout({
  art,
  globeR,
  onLoad,
  onError,
  surfaceClassName = styles.surface,
  shadeClassName = styles.shade,
}: CutoutProps & { surfaceClassName?: string; shadeClassName?: string }) {
  const clip = shapeClip(globeOutline(art, globeR));
  const layers = (
    <>
      <div className={surfaceClassName} data-art style={clip}>
        <img
          className={styles.art}
          src={art.src}
          alt=""
          draggable={false}
          style={artStyle(art, globeR)}
          onLoad={onLoad}
          onError={(event) => {
            if (fallbackAsset(event.currentTarget, "src", tileArtFallbackUrl)) return;
            onError?.(event);
          }}
        />
      </div>
      {/* The rim light is an inset shadow of a circle; a shape gets its rim from `.shape`. */}
      <div
        className={shadeClassName}
        style={clip && { ...clip, boxShadow: "none" }}
      />
    </>
  );
  return clip ? <div className={styles.shape}>{layers}</div> : layers;
}

/** The cut-out planet as a picture with a thin atmosphere around it. */
export function PlanetGlobe({
  label,
  ...cutout
}: CutoutProps & { label: string }) {
  const size = cutout.globeR * 2;
  return (
    <div
      className={styles.globe}
      data-shaped={cutout.art.outline ? true : undefined}
      role="img"
      aria-label={label}
      style={{ width: size, height: size }}
    >
      <PlanetCutout {...cutout} />
    </div>
  );
}
