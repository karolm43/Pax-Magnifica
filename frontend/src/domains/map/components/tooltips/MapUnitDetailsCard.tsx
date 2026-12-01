import { UnitDetailsCard } from "@/domains/cards/components/UnitDetailsCard";
import { lookupUnit } from "@/entities/lookup/units";
import { useGameData } from "@/state/useGameContext";
import { type MapLayout } from "@/domains/map/components/mapLayout";
import { MapTooltipPositioner } from "@/domains/map/components/MapTooltipPositioner";
import type { TooltipUnit } from "@/hooks/useTabsAndTooltips";
import type { BoardRotation } from "@/domains/map/boardRotation";

type Props = {
  tooltipUnit: TooltipUnit | null;
  mapPadding?: number;
  mapZoom?: number;
  mapLayout?: MapLayout;
  boardRotation?: BoardRotation | null;
};

export function MapUnitDetailsCard({
  tooltipUnit,
  mapPadding,
  mapZoom,
  mapLayout = "panels",
  boardRotation = null,
}: Props) {
  const gameData = useGameData();
  if (!tooltipUnit || !tooltipUnit.unitId || !tooltipUnit.faction) return null;
  const playerData = gameData?.playerData;

  const activePlayer = playerData?.find(
    (player) => player.faction === tooltipUnit.faction
  );

  const lookupFaction = activePlayer?.faction || tooltipUnit.faction;
  const unitIdToUse =
    lookupUnit(tooltipUnit.unitId, lookupFaction, activePlayer)?.id ||
    tooltipUnit.unitId;

  return (
    <MapTooltipPositioner
      coords={tooltipUnit.coords}
      mapPadding={mapPadding}
      mapZoom={mapZoom}
      mapLayout={mapLayout}
      boardRotation={boardRotation}
      zIndexVar="var(--z-map-unit-details)"
      applyBrowserScale
    >
      <UnitDetailsCard unitId={unitIdToUse} color={activePlayer?.color} />
    </MapTooltipPositioner>
  );
}
