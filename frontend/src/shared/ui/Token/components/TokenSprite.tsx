import React, { useState } from "react";
import cx from "clsx";
import { TokenSprite as TokenSpriteData } from "../tokenSprites";
import { sheetUrl } from "@/shared/assets/resolveAsset";
import { hasTokenHd, tokenArtUrl } from "@/shared/assets/tokenArt";
import "../tokenSprites.css";

type TokenSpriteProps = React.HTMLAttributes<HTMLDivElement> & {
  sprite: TokenSpriteData;
  /** The same picture as a single file: its sharper copy is drawn in the frame when there is one. */
  imagePath: string;
  alt: string;
};

export function TokenSprite({
  sprite,
  imagePath,
  alt,
  className,
  style,
  ...props
}: TokenSpriteProps): React.ReactElement {
  const [failedPath, setFailedPath] = useState<string>();
  const hd = hasTokenHd(imagePath) && failedPath !== imagePath;
  return (
    <div
      role="img"
      aria-label={alt}
      {...props}
      style={{
        width: sprite.width,
        height: sprite.height,
        // Sprite sheet żetonów z LOKALNEGO backendu (`/static/tokens/sheets/...`),
        // bez CDN AsyncTI4 (R2.1).
        ...(!hd && {
          backgroundImage: `url("${sheetUrl("tokens", sprite.sheet)}")`,
          backgroundSize: `${sprite.sheetWidth}px ${sprite.sheetHeight}px`,
          backgroundPosition: `-${sprite.x}px -${sprite.y}px`,
        }),
        ...style,
      }}
      className={cx("token-sprite", className)}
    >
      {hd && (
        <img
          src={tokenArtUrl(imagePath)}
          alt=""
          className="token-sprite-hd"
          onError={() => setFailedPath(imagePath)}
        />
      )}
    </div>
  );
}
