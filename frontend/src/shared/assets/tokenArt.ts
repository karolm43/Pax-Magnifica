/**
 * Address of a token, marker or attachment picture: the sharper copy from `assets/tokens_hd/` when
 * the asset manifest has it, otherwise the original. The copy has four times the pixels, so a place
 * that draws the file at its natural size takes `tokenArtNatural`, which sets the original size.
 */
import type { SyntheticEvent } from "react";
import { assetUrl, fallbackAsset, hasAsset } from "./resolveAsset";
import { TOKEN_SIZES } from "./tokenSizes.generated";

/** `/tokens/token_mirage.png` -> `tokens/token_mirage`. */
function stemOf(imagePath: string): string {
  return imagePath.replace(/^\/+/, "").replace(/\.[^./]+$/, "");
}

/** Whether the token has a sharper copy. */
export function hasTokenHd(imagePath: string): boolean {
  return hasAsset(`tokens_hd/${stemOf(imagePath)}.webp`);
}

export function tokenArtUrl(imagePath: string): string {
  return assetUrl(hasTokenHd(imagePath) ? `/tokens_hd/${stemOf(imagePath)}.webp` : imagePath);
}

/** Original URL for a sharper copy that failed to load, or null when the image is not one. */
export function tokenArtFallbackUrl(currentSrc: string | null | undefined): string | null {
  const match = /\/static\/tokens_hd\/(.+)\.webp$/.exec(currentSrc ?? "");
  return match ? assetUrl(`/${match[1]}.png`) : null;
}

/** `onError` of an `<img>` with a token address: a sharper copy that is missing gives way to the original. */
export function onTokenArtError(event: SyntheticEvent<HTMLImageElement>): void {
  fallbackAsset(event.currentTarget, "src", tokenArtFallbackUrl);
}

/** `<img>` attributes for a token whose size is set by CSS. */
export function tokenArt(imagePath: string) {
  return { src: tokenArtUrl(imagePath), onError: onTokenArtError };
}

/** The same for an `<image>` inside an SVG. */
export function tokenArtHref(imagePath: string) {
  return {
    href: tokenArtUrl(imagePath),
    onError: (event: SyntheticEvent<SVGImageElement>) => {
      fallbackAsset(event.currentTarget, "href", tokenArtFallbackUrl);
    },
  };
}

/** `<img>` attributes for a token drawn at the natural size of its original file. */
export function tokenArtNatural(imagePath: string) {
  const size = hasTokenHd(imagePath) ? TOKEN_SIZES[stemOf(imagePath)] : undefined;
  return { ...tokenArt(imagePath), width: size?.[0], height: size?.[1] };
}
