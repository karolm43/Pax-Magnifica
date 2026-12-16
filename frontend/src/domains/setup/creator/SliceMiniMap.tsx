/*
 * R44.5d: look from home (bottom) toward Mecatol (up). Slots 0 then 1
 * form the spine, 2 and 3 flank home, and 4 bridges 2 and 1 on the left.
 * Inspecting a system never picks or rerolls the slice.
 */
import { useEffect, useState, type CSSProperties } from "react";
import { Modal, Tooltip } from "@/ds";
import { getTileById, systemDisplayName } from "@/entities/lookup/systems";
import { getPlanetData } from "@/entities/lookup/planets";
import {
  ensureUnchartedTileFilter,
  getTileBackdropFilter,
  isUnchartedSpaceTile,
} from "@/entities/geometry/tileBackdropFilter";
import type { Tile, TilePlanet } from "@/entities/game/types";
import { SystemDetailsCard } from "@/domains/cards/components/SystemDetailsCard/SystemDetailsCard";
import { PlanetDetailsCard } from "@/domains/cards/components/PlanetDetailsCard/PlanetDetailsCard";
import { getSystemFeatures, systemAnomalies } from "@/domains/map/components/SystemDossier/featureRules";
import { prettifyId } from "@/domains/game-shell/components/GameEventPanel/eventFormatting";
import { assetUrl } from "@/shared/assets/resolveAsset";
import styles from "./MiltyPreview.module.css";

/** Axial (q, r) offsets of the five slots around the home at (0, 0). */
const SLOT_OFFSETS: ReadonlyArray<readonly [number, number]> = [
  [0, -1],
  [0, -2],
  [-1, 0],
  [1, -1],
  [-1, -1],
];

/** Hex centre of axial (q, r) as percentages of the mini-map box. */
function slotStyle(q: number, r: number): CSSProperties {
  // Flat-top footprint: five radii wide, three hex heights tall.
  return {
    left: `${50 + q * 30}%`,
    top: `${((r + q / 2 + 2.5) / 3) * 100}%`,
  };
}

// A proposed system has printed planets but no board position, forces or tokens.
// Use the map's read-only details, not the live dossier's host editing controls.
function previewTile(systemId: string): Tile {
  const planets: Record<string, TilePlanet> = {};
  for (const id of getTileById(systemId)?.planets ?? []) {
    planets[id] = {
      controlledBy: undefined, commodities: null, planetaryShield: false,
      tokens: [], attachments: [], actionCards: [], unitsByFaction: {},
      techSpecialties: getPlanetData(id)?.techSpecialties ?? [], exhausted: false,
    };
  }
  const tile: Tile = {
    systemId, position: "undrafted", planets, controlledBy: undefined,
    tokens: [], unitsByFaction: {}, hasAnomaly: false, hasAttachments: false,
    hasTechSkips: Object.values(planets).some(p => p.techSpecialties.length > 0),
    properties: { x: 0, y: 0, hexOutline: { points: [], sides: [], midpoints: [] } },
    highestProduction: 0, commandCounters: [], entityPlacements: [],
  };
  tile.hasAnomaly = systemAnomalies(tile).length > 0;
  return tile;
}

function systemSummary(tile: Tile) {
  const lines = getSystemFeatures(tile, {}).map(feature => feature.name);
  for (const id of Object.keys(tile.planets)) {
    const planet = getPlanetData(id);
    if (!planet) continue;
    const traits = planet.planetTypes ?? (planet.planetType ? [planet.planetType] : []);
    lines.push([
      `${planet.name} ${planet.resources}/${planet.influence}`,
      ...[...traits, ...(planet.techSpecialties ?? [])].map(t => prettifyId(t.toLowerCase())),
      (planet.legendaryAbilityName || planet.legendaryAbilityText) && "Legendary",
    ].filter(Boolean).join(" · "));
  }
  return lines.join("\n") || "Empty space";
}

export function SliceMiniMap({ tiles }: { tiles: readonly string[] }) {
  const [detail, setDetail] = useState<Tile | null>(null);
  const hasUncharted = tiles.some((id) => isUnchartedSpaceTile(getTileById(id)));
  useEffect(() => {
    if (hasUncharted) ensureUnchartedTileFilter();
  }, [hasUncharted]);
  return (
    <div
      className={styles.miniMap}
      role="group"
      aria-label="Slice map"
    >
      <span
        className={`${styles.miniTile} ${styles.miniHome}`}
        style={slotStyle(0, 0)}
        role="img"
        aria-label="Home"
      />
      {tiles.map((tileId, index) => {
        const [q, r] = SLOT_OFFSETS[index] ?? [0, 0];
        const tile = getTileById(tileId);
        const image = tile?.imagePath ? assetUrl(`/tiles/${tile.imagePath}`) : null;
        const filter = getTileBackdropFilter(tile);
        const name = systemDisplayName(tileId, tileId);
        const system = previewTile(tileId);
        const summary = systemSummary(system);
        return (
          <Tooltip key={`${tileId}-${index}`} label={<span className={styles.summaryLines}>{summary}</span>}>
            <button type="button" className={styles.miniTile} style={slotStyle(q, r)}
              aria-label={name} aria-description={summary} aria-haspopup="dialog"
              onClick={() => setDetail(system)}>
              {image ? <img src={image} alt="" loading="lazy" style={filter ? { filter } : undefined} /> :
                <span className={styles.miniFallback}>{tileId}</span>}
            </button>
          </Tooltip>
        );
      })}
      {detail && (
        <Modal opened centered onClose={() => setDetail(null)}
          title={systemDisplayName(detail.systemId, detail.systemId)}
          ariaLabel={systemDisplayName(detail.systemId, detail.systemId)}
          size={Object.keys(detail.planets).length ? 750 : 390}>
          <div className={styles.details}>
            <SystemDetailsCard tile={detail} allTiles={{}} />
            {Object.keys(detail.planets).map(id => <PlanetDetailsCard key={id} planetId={id} />)}
          </div>
        </Modal>
      )}
    </div>
  );
}
