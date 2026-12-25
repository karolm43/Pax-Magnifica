import { useRef } from "react";
import { useParams } from "react-router-dom";
import { DEFAULT_GAME_ID } from "@/config";
import { usePlayerData } from "@/api/usePlayerData";
import type { ActivityPlayer } from "@/api/useBoardEditor";
import { useGameData } from "@/state/useGameContext";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";
import { getPlanetsByTileId } from "@/entities/lookup/planets";
import type { PlayerDataResponse } from "@/entities/data/types";
import { resolveSystemName } from "../GameEventPanel/eventFormatting";
import type { ActivityContext } from "./describeActivity";

const selectTilePositions = (data: PlayerDataResponse) => data.tilePositions;
const NO_PLAYERS: Record<string, ActivityPlayer> = {};

/**
 * Kontekst do opisu wpisów feedu (nazwy systemów, podpowiedzi planet, mapa kart strategii).
 * Wspólny dla panelu Activity i innych miejsc opisujących wpisy feedu.
 *
 * T-0926: passed to memoized rows, so it keeps its identity while what it reads is unchanged —
 * a refetch with only a new feed entry must not describe every old entry again.
 */
export function useActivityContext(
  players: Record<string, ActivityPlayer> | undefined,
): ActivityContext {
  const params = useParams<{ mapid: string }>();
  // Trasa `/game` nie ma `mapid` - pusty identyfikator dawał 404 i nierozwiązane nazwy systemów.
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const { data: tilePositions } = usePlayerData(gameId, {
    select: selectTilePositions,
  });
  const gameData = useGameData();
  const previous = useRef<{
    players: Record<string, ActivityPlayer> | undefined;
    tilePositions: ReturnType<typeof selectTilePositions> | undefined;
    gameData: ReturnType<typeof useGameData>;
    key: string;
    ctx: ActivityContext;
  } | null>(null);
  // T-0926: no need to build maps or stringify when React hands back the same references.
  if (
    previous.current &&
    previous.current.players === players &&
    previous.current.tilePositions === tilePositions &&
    previous.current.gameData === gameData
  ) {
    return previous.current.ctx;
  }

  const roster = players ?? NO_PLAYERS;
  const positionToSystemId: Record<string, string> = {};
  for (const entry of tilePositions ?? []) {
    const [pos, systemId] = entry.split(":");
    if (pos && systemId) positionToSystemId[pos] = systemId;
  }
  // Pełne nazwy frakcji (jak w całym UI), nie nazwy miejsc z setupu („Player p1”; plan U5/Z13).
  const factionNames: Record<string, string> = {};
  for (const [id] of Object.entries(roster)) {
    const web = gameData?.playerData?.find((p) => p.discordId === id);
    const factionName = web ? getPlayerFactionDisplayName(web)?.trim() : "";
    if (factionName) factionNames[id] = factionName;
  }
  const strategyCardIdMap = gameData?.strategyCardIdMap;
  const key = JSON.stringify([roster, positionToSystemId, factionNames, strategyCardIdMap]);
  const cached = previous.current;
  if (cached?.key === key) {
    previous.current = { ...cached, players, tilePositions, gameData };
    return cached.ctx;
  }

  const named: Record<string, ActivityPlayer> = {};
  for (const [id, player] of Object.entries(roster)) {
    const factionName = factionNames[id];
    named[id] = factionName ? { ...player, faction_name: factionName } : player;
  }
  const ctx: ActivityContext = {
    players: named,
    systemName: (pos) => resolveSystemName(pos, positionToSystemId),
    systemHint: (pos) => {
      const systemId = positionToSystemId[pos];
      if (!systemId) return "";
      const planets = getPlanetsByTileId(systemId.replace(/^0+/, "") || systemId);
      if (planets.length === 0) return "No planets";
      return planets
        .map((p) => `${p.name}: ${p.resources} resources / ${p.influence} influence`)
        .join("\n");
    },
    strategyCardIdMap,
  };
  previous.current = { players, tilePositions, gameData, key, ctx };
  return ctx;
}
