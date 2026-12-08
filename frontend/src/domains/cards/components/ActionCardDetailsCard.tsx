import { Image } from "@/ds";
import { getActionCard } from "@/entities/lookup/actionCards";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { headerWindow } from "@/shared/rulesText/timingSegments";
import { DetailsCard } from "@/shared/ui/DetailsCard";
import { PaxCardMark } from "@/shared/ui/PaxCardMark";
import { lookupLoreOr } from "@/entities/lore/lookupLore";

type Props = {
  actionCardId: string;
  /**
   * Quick-play view (hand dock popover): the card without the card-back tile. Same content as the
   * full view - name, phase, timing window, rules text and flavour are always shown.
   */
  quick?: boolean;
};

export function ActionCardDetailsCard({ actionCardId, quick = false }: Props) {
  const actionCardData = getActionCard(actionCardId);

  if (!actionCardData) return null;
  const flavor = lookupLoreOr("actionCard", actionCardData.alias, actionCardData.flavorText);
  const phase = actionCardData.phase ? `${actionCardData.phase} phase` : null;
  const title = (
    <>
      {actionCardData.name} <PaxCardMark category="action_cards" id={actionCardData.alias} />
    </>
  );

  if (quick) {
    return (
      <DetailsCard width={300} color="yellow">
        <DetailsCard.Title
          title={title}
          type="Action card"
          meta={[phase]}
        />
        <DetailsCard.Section
          title={headerWindow(actionCardData.window, actionCardData.text)}
          content={actionCardData.text}
        />
        {flavor && <DetailsCard.Flavor>{flavor}</DetailsCard.Flavor>}
      </DetailsCard>
    );
  }

  return (
    <DetailsCard width={340} color="yellow">
      <DetailsCard.Title
        title={title}
        type="Action card"
        meta={[phase]}
        icon={
          <DetailsCard.Icon
            shape="card"
            icon={
              <Image
                src={assetUrl("/player_area/cardback_action.jpg")}
                alt=""
              />
            }
          />
        }
      />
      <DetailsCard.Section
        title={headerWindow(actionCardData.window, actionCardData.text)}
        content={actionCardData.text}
      />
      {flavor && <DetailsCard.Flavor>{flavor}</DetailsCard.Flavor>}
    </DetailsCard>
  );
}
