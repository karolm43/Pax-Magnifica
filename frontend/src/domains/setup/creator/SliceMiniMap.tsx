/*
 * A slice as a small map (R44.5d, T-0535): the empty home in the centre and
 * its five systems in slot order around it — slot 0 (centre tile) and slot 1
 * (ring 1) above the home on the path to Mecatol, slot 2 clockwise, slot 3
 * counter-clockwise and slot 4 the equidistant system. Tiles are drawn with
 * their art (`getTileById` + `assetUrl("/tiles/" + imagePath)`, the same way
 * `CreussFxMarks` draws them); unknown ids fall back to a labelled chip.
 * Display only — no picking here.
 */
import type { CSSProperties } from "react";
import { getTileById } from "@/entities/lookup/systems";
import { assetUrl } from "@/shared/assets/resolveAsset";
import styles from "./MiltyPreview.module.css";

/** Axial (q, r) offsets of the five slots around the home at (0, 0). */
const SLOT_OFFSETS: ReadonlyArray<readonly [number, number]> = [
  [0, -2], // 0 centre tile, ring 2 toward Mecatol
  [0, -1], // 1 ring 1 toward Mecatol
  [1, -1], // 2 ring-3 neighbour clockwise
  [-1, 0], // 3 ring-3 neighbour counter-clockwise
  [1, 0], // 4 equidistant
];

const SQRT3 = Math.sqrt(3);

/** Hex centre of axial (q, r) as percentages of the mini-map box. */
function slotStyle(q: number, r: number): CSSProperties {
  const x = 1.5 * q;
  const y = SQRT3 * (r + q / 2);
  return {
    left: `${50 + (x / 5) * 100}%`,
    top: `${52 + (y / 3.4) * 100}%`,
  };
}

export function SliceMiniMap({ tiles }: { tiles: readonly string[] }) {
  const labels = tiles
    .map((tileId) => getTileById(tileId)?.name ?? tileId)
    .join(", ");
  return (
    <div
      className={styles.miniMap}
      role="img"
      aria-label={`Slice map around an empty home: ${labels}`}
    >
      <span
        className={`${styles.miniTile} ${styles.miniHome}`}
        style={slotStyle(0, 0)}
        aria-hidden
      >
        Home
      </span>
      {tiles.map((tileId, index) => {
        const [q, r] = SLOT_OFFSETS[index] ?? [0, 0];
        const tile = getTileById(tileId);
        const image = tile?.imagePath ? assetUrl(`/tiles/${tile.imagePath}`) : null;
        const name = tile?.name ?? tileId;
        return (
          <span
            key={`${tileId}-${index}`}
            className={styles.miniTile}
            style={slotStyle(q, r)}
            title={`${name} (${tileId})`}
          >
            {image ? (
              <img src={image} alt={name} loading="lazy" />
            ) : (
              <span className={styles.miniFallback}>{tileId}</span>
            )}
          </span>
        );
      })}
    </div>
  );
}
