/**
 * Address of a tile's graphics: the sharper copy from `assets/tiles_hd/` when the
 * asset manifest has it, otherwise the original tile from `assets/tiles/`. Layout,
 * masks and brightness stay keyed by the original image path (`tileOutline`,
 * `tileBackdropFilter`); only the picture changes.
 */
import { assetUrl, hasAsset } from "./resolveAsset";

type TileArtKind = "map" | "planet";

export function tileArtUrl(imagePath: string, kind: TileArtKind): string {
  const stem = imagePath.replace(/\.[^./]+$/, "");
  const hdKey = `tiles_hd/${kind}/${stem}.webp`;
  if (hasAsset(hdKey)) return assetUrl(`/${hdKey}`);
  return assetUrl(`/tiles/${imagePath}`);
}

/**
 * Original tile URL for a failed HD tile image, or null when the current image is
 * not an HD tile — so a missing original does not loop.
 */
export function tileArtFallbackUrl(currentSrc: string | null | undefined): string | null {
  const match = /\/static\/tiles_hd\/(?:map|planet)\/(.+)\.webp$/.exec(currentSrc ?? "");
  return match ? assetUrl(`/tiles/${match[1]}.png`) : null;
}
