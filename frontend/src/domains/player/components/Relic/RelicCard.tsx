import { Image } from "@/ds";
import { getRelicCopyData } from "@/entities/lookup/relics";
import { DetailsCard } from "@/shared/ui/DetailsCard";
import { PaxCardMark } from "@/shared/ui/PaxCardMark";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { lookupLoreOr } from "@/entities/lore/lookupLore";

type Props = {
  relicId: string;
  /** Which physical copy of a repeated relic (PAX Shard of the Throne, T-0245). */
  copyNumber?: number;
};

export function RelicCard({ relicId, copyNumber }: Props) {
  const relicData = getRelicCopyData(relicId, copyNumber);

  if (!relicData) return null;
  const relicLore = lookupLoreOr("relic", relicData.alias, relicData.flavourText);

  const isFake = relicData.isFakeRelic ?? false;
  const iconSrc = isFake ? assetUrl("/tokens/token_frontier.webp") : "/relicicon.webp";

  return (
    <DetailsCard width={320} color={isFake ? "none" : "gold"}>
      <DetailsCard.Title
        title={
          <>
            {relicData.name}{" "}
            <PaxCardMark category={isFake ? "explores" : "relics"} id={relicId} />
          </>
        }
        subtitle={isFake ? "Frontier Explore" : "Relic"}
        icon={
          <DetailsCard.Icon
            shape="relic"
            icon={<Image src={iconSrc} w={30} h={30} />}
          />
        }
      />
      <DetailsCard.Section
        title="Effect"
        content={relicData.text?.replace(/\n/g, "\n\n") || "No description available."}
      />
      {relicLore && <DetailsCard.Flavor quiet={isFake}>{relicLore}</DetailsCard.Flavor>}
    </DetailsCard>
  );
}
