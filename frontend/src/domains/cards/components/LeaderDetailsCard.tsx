import { Image } from "@/ds";
import type { LeaderData } from "@/entities/data/types";
import { getLeaderById } from "@/entities/lookup/leaders";
import { headerWindow } from "@/shared/rulesText/timingSegments";
import { DetailsCard } from "@/shared/ui/DetailsCard";
import { CardLore } from "@/shared/ui/DetailsCard/CardLore";
import { PaxCardMark } from "@/shared/ui/PaxCardMark";
import { leaderPortraitSrc } from "@/entities/lookup/showLeader";
import { useIsTwilightsFallMode } from "@/hooks/useIsTwilightsFallMode";

type Props = {
  leaderId: string;
  /** Faction record override (Codex DS catalog; omitted = official lookup). */
  leader?: LeaderData;
};

export function LeaderDetailsCard({
  leaderId,
  leader: leaderOverride,
}: Props) {
  const leaderData = leaderOverride ?? getLeaderById(leaderId);
  const isTwilightsFallMode = useIsTwilightsFallMode();

  if (!leaderData) return null;

  const displayName =
    (isTwilightsFallMode && leaderData.tfName) || leaderData.name;
  const displayTitle =
    (isTwilightsFallMode && leaderData.tfTitle) || leaderData.title;
  const displayAbilityWindow =
    (isTwilightsFallMode && leaderData.tfAbilityWindow) ||
    leaderData.abilityWindow;
  const displayAbilityText =
    (isTwilightsFallMode && leaderData.tfAbilityText) || leaderData.abilityText;

  const portraitSrc = leaderPortraitSrc(leaderData);
  const portrait = portraitSrc ? (
    <DetailsCard.Icon
      shape="leader"
      icon={<Image src={portraitSrc} alt="" />}
    />
  ) : undefined;

  return (
    <DetailsCard width={340} color="green">
      <DetailsCard.Title
        title={
          <>
            {displayName} <PaxCardMark category="leaders" id={leaderId} />
          </>
        }
        type={leaderData.type}
        meta={[displayTitle]}
        icon={portrait}
      />
      {leaderData.unlockCondition && (
        <DetailsCard.Section
          title="Unlocks"
          content={leaderData.unlockCondition}
        />
      )}
      <DetailsCard.Section
        title={headerWindow(displayAbilityWindow, displayAbilityText)}
        content={displayAbilityText}
      />
      <CardLore kind="leader" id={leaderId} />
    </DetailsCard>
  );
}
