import type { ReactNode } from "react";
import type { Planet } from "@/entities/data/types";
import { PlanetCardCore, usePlanetCardModel } from "@/shared/ui/PlanetCard";
import { lookupLoreOr } from "@/entities/lore/lookupLore";
import { DetailsCard } from "@/shared/ui/DetailsCard";
import { TilePlanet } from "@/entities/game/types";
import { PlanetActionCardsSection } from "../PlanetAbilityDetailsCard/PlanetActionCardsSection";

type Props = {
  planetId: string;
  planetTile?: TilePlanet;
  /** Record override (Codex DS catalog; omitted = official lookup). */
  planet?: Planet;
};

/**
 * The planet dossier — the popover behind the rack card, the map tooltip and
 * the setup screen. The shared core supplies the mark, values, skips,
 * legendary ability and attachments; this file only stacks them into
 * `DetailsCard` and adds the sheet's own lore/action-card sections.
 */
export function PlanetDetailsCard({ planetId, planetTile, planet }: Props) {
  const model = usePlanetCardModel(planetId, { tile: planetTile, planet });
  if (!model) return null;

  const planetLore = lookupLoreOr(
    "planet",
    model.data.id,
    model.data.flavourText,
  );
  const meta: ReactNode[] = [
    model.controlledBy,
    model.isExhausted ? "Exhausted" : null,
  ].filter(Boolean);

  return (
    <DetailsCard width={340} color={model.detailsColor}>
      <DetailsCard.Title
        title={model.name}
        type={model.typeLabel}
        meta={meta}
        icon={
          <DetailsCard.Icon
            shape="planet"
            icon={<PlanetCardCore.Glyph model={model} />}
          />
        }
      />
      <PlanetCardCore.Values model={model} layout="facts" />
      <PlanetCardCore.Legendary model={model} />
      <PlanetCardCore.Attachments model={model} variant="list" />
      <PlanetActionCardsSection actionCards={model.tile?.actionCards} />
      {planetLore && <DetailsCard.Flavor quiet>{planetLore}</DetailsCard.Flavor>}
    </DetailsCard>
  );
}
