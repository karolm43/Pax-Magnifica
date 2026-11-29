import { useState } from "react";
import { IconChevronDown, IconChevronUp } from "@tabler/icons-react";
import { Image } from "@/ds";
import { getActionCard } from "@/entities/lookup/actionCards";
import { assetUrl } from "@/shared/assets/resolveAsset";
import { DetailsCard } from "@/shared/ui/DetailsCard";
import { lookupLoreOr } from "@/entities/lore/lookupLore";
import styles from "./ActionCardDetailsCard.module.css";

type Props = {
  actionCardId: string;
  /**
   * Quick-play view (hand dock popover): name + timing window + rules text only, no card-back
   * tile. Phase and flavour wait behind an on-demand "Phase & lore" expander.
   */
  quick?: boolean;
};

export function ActionCardDetailsCard({ actionCardId, quick = false }: Props) {
  const actionCardData = getActionCard(actionCardId);
  const [more, setMore] = useState(false);

  if (!actionCardData) return null;
  const flavor = lookupLoreOr("actionCard", actionCardData.alias, actionCardData.flavorText);
  const phase = actionCardData.phase ? `${actionCardData.phase} phase` : null;

  if (quick) {
    const hasMore = Boolean(phase || flavor);
    return (
      <DetailsCard width={300} color="yellow">
        <DetailsCard.Title title={actionCardData.name} type="Action card" />
        <DetailsCard.Section title={actionCardData.window} content={actionCardData.text} />
        {hasMore && (
          <div className={styles.more}>
            <button
              type="button"
              className={styles.moreToggle}
              aria-expanded={more}
              onClick={() => setMore((open) => !open)}
            >
              {more ? "Hide phase & lore" : "Phase & lore"}
              {more ? (
                <IconChevronUp size={12} aria-hidden="true" />
              ) : (
                <IconChevronDown size={12} aria-hidden="true" />
              )}
            </button>
            {more && phase && <p className={styles.phase}>{phase}</p>}
            {more && flavor && <DetailsCard.Flavor>{flavor}</DetailsCard.Flavor>}
          </div>
        )}
      </DetailsCard>
    );
  }

  return (
    <DetailsCard width={340} color="yellow">
      <DetailsCard.Title
        title={actionCardData.name}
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
        title={actionCardData.window}
        content={actionCardData.text}
      />
      {flavor && <DetailsCard.Flavor>{flavor}</DetailsCard.Flavor>}
    </DetailsCard>
  );
}
