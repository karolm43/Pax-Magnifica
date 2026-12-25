import type { ImgHTMLAttributes } from "react";
import { tileOutline } from "@/entities/geometry/tileOutline";
import { getTileById } from "@/entities/lookup/systems";
import { fallbackAsset } from "@/shared/assets/resolveAsset";
import { tileArtFallbackUrl, tileArtUrl } from "@/shared/assets/tileArt";
import { boardImageLoadingProps } from "@/shared/ui/imageLoading";

type TileProps = ImgHTMLAttributes<HTMLImageElement> & {
  systemId: string;
};

export const Tile = ({ systemId, alt, onError, ...imgProps }: TileProps) => {
  const tile = getTileById(systemId);

  if (!tile) return null;
  const outline = tileOutline(systemId);

  return (
    <img
      {...boardImageLoadingProps}
      {...imgProps}
      src={tileArtUrl(tile.imagePath, "map")}
      width={outline.width}
      height={outline.height}
      alt={alt || `System ${systemId}`}
      onError={(event) => {
        if (fallbackAsset(event.currentTarget, "src", tileArtFallbackUrl)) return;
        onError?.(event);
      }}
    />
  );
};
