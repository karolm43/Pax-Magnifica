import { useMemo } from "react";
import { useParams } from "react-router-dom";
import { usePlayerData } from "@/api/usePlayerData";
import { DEFAULT_GAME_ID } from "@/config";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import type { PlayerData } from "@/entities/data/types";
import { resolvePrimaryRgb } from "@/entities/lookup/colors";

/** How a seat is drawn: display name, RGB triple for the glow and the faction icon. */
export type Look = { name: string; rgb: string; faction: string | null };
export type LookOf = (id: string) => Look;

function rgbOf(player: PlayerData | undefined): string {
  const rgb = player?.color ? resolvePrimaryRgb(player.color) : undefined;
  return rgb ? `${rgb.red} ${rgb.green} ${rgb.blue}` : "148 163 184";
}

/** The table's seats (player panel data), looked up by player id. */
export function usePlayers() {
  const params = useParams<{ mapid: string }>();
  const { data: webData } = usePlayerData(params.mapid ?? DEFAULT_GAME_ID);
  const players = useMemo(() => webData?.playerData ?? [], [webData?.playerData]);
  const byId = useMemo(() => new Map(players.map((p) => [p.discordId, p])), [players]);
  const lookOf = (id: string): Look => {
    const p = byId.get(id);
    return {
      name: p ? getPlayerFactionDisplayName(p) : id,
      rgb: rgbOf(p),
      faction: p?.faction ?? null,
    };
  };
  return { byId, lookOf, round: webData?.gameRound };
}
