import { assetUrl } from "@/shared/assets/resolveAsset";

/** Galvanize token of ONE unit (battle / invasion windows) - the map's token image. */
export function GalvanizedIcon({ size = 16, className }: { size?: number; className?: string }) {
  return (
    <img
      src={assetUrl("/extra/marker_galvanize.png")}
      alt="Galvanized"
      title="Galvanized: rolls 1 additional die"
      height={size}
      className={className}
      draggable={false}
    />
  );
}
