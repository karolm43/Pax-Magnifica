import { PlayerData } from "@/entities/data/types";
import { usePlayerCardComputedData } from "@/domains/player/components/PlayerCardShared/usePlayerCardComputedData";
import { getPlayerCardLayoutFields } from "@/domains/player/components/PlayerCardShared/getPlayerCardLayoutFields";
import { PlayerCardDeck } from "@/domains/player/components/PlayerCardShared/PlayerCardDeck";
import { PlayerCardBox } from "@/domains/player/components/PlayerCardBox";
import { PlayerCardHeaderFull } from "@/domains/player/components/PlayerCardHeader/PlayerCardHeaderCompact";
import { useSettingsStore } from "@/state/appStore";
import { useGameData } from "@/state/useGameContext";
import { getTableName } from "@/entities/game/playerUtils";

type Props = {
  playerData: PlayerData;
};

/**
 * The expanded player card (Players tab): the full-size header over the shared
 * compartment deck. The deck reflows itself to the card's width, so this
 * composition owns nothing but the enclosure and the header.
 */
export default function PlayerCard(props: Props) {
  const settings = useSettingsStore((state) => state.settings);
  const best = Math.max(1, ...(useGameData()?.playerData ?? []).map((p) => p.totalVps));
  const player = getPlayerCardLayoutFields(props.playerData);
  const { factionImageUrl: factionUrl } = usePlayerCardComputedData(
    props.playerData
  );

  return (
    <PlayerCardBox
      color={player.color}
      isActive={player.active}
      faction={player.faction}
    >
      <PlayerCardHeaderFull
        userName={getTableName(props.playerData)}
        playerId={props.playerData.discordId}
        faction={player.faction}
        factionDisplayName={player.factionDisplayName}
        color={player.color}
        factionImageUrl={factionUrl ?? ""}
        isSpeaker={player.isSpeaker}
        isTyrant={player.isTyrant}
        scs={player.scs}
        exhaustedSCs={player.exhaustedSCs}
        unfollowedSCs={player.unfollowedSCs}
        passed={player.passed}
        active={player.active}
        neighbors={player.neighbors}
        showNeighbors={settings.showPlayerAreaNeighborship}
        points={props.playerData.totalVps}
        leads={props.playerData.totalVps === best}
      />

      <PlayerCardDeck playerData={props.playerData} />
    </PlayerCardBox>
  );
}
