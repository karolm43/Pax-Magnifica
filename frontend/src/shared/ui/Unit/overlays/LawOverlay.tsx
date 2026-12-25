import { tokenArtNatural } from "@/shared/assets/tokenArt";

type LawOverlayProps = {
  tokenPath: string;
  alt: string;
};

export function LawOverlay({ tokenPath, alt }: LawOverlayProps) {
  return (
    <img
      {...tokenArtNatural(tokenPath)}
      alt={alt}
      style={{
        position: "absolute",
        top: "0",
        left: "0",
      }}
    />
  );
}
