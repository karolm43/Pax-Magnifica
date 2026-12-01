import { PlanetDetailsCard } from "@/domains/cards/components/PlanetDetailsCard";
import { usePlanet } from "@/hooks/usePlanet";
import { type MapLayout } from "@/domains/map/components/mapLayout";
import { MapTooltipPositioner } from "@/domains/map/components/MapTooltipPositioner";
import type { TooltipPlanet } from "@/domains/map/components/hooks/useMapTooltips";
import type { BoardRotation } from "@/domains/map/boardRotation";

type Props = {
  tooltipPlanet: TooltipPlanet | null;
  mapPadding?: number;
  mapZoom?: number;
  mapLayout?: MapLayout;
  boardRotation?: BoardRotation | null;
};

export function MapPlanetDetailsCard({
  tooltipPlanet,
  mapPadding,
  mapZoom,
  mapLayout = "panels",
  boardRotation = null,
}: Props) {
  const planetTile = usePlanet(tooltipPlanet?.planetId ?? "");
  if (!tooltipPlanet || !tooltipPlanet.planetId) return null;

  return (
    <MapTooltipPositioner
      coords={tooltipPlanet.coords}
      mapPadding={mapPadding}
      mapZoom={mapZoom}
      mapLayout={mapLayout}
      boardRotation={boardRotation}
      zIndexVar="var(--z-map-planet-details)"
      applyBrowserScale
    >
      <PlanetDetailsCard
        planetId={tooltipPlanet.planetId}
        planetTile={planetTile}
      />
    </MapTooltipPositioner>
  );
}
