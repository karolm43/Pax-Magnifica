import { getExploration } from "@/entities/lookup/explorations";
import { getLeaderById } from "@/entities/lookup/leaders";
import { leaderPortraitSrc } from "@/entities/lookup/showLeader";
import { assetUrl } from "@/shared/assets/resolveAsset";
import type { NamedKind } from "./Named";

/** Small picture of a named card, when there is one: a leader's portrait or the card's back. */
export function cardPicture(kind: NamedKind, id: string): string | undefined {
  if (kind === "actionCard") return assetUrl("/player_area/cardback_action.jpg");
  if (kind === "explore") {
    const type = getExploration(id)?.type;
    return type && assetUrl(`/player_area/cardback_${type.toLowerCase()}.jpg`);
  }
  const leader = kind === "leader" ? getLeaderById(id) : undefined;
  return leader && leaderPortraitSrc(leader);
}
