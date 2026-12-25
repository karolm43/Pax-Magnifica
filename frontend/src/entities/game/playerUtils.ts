import { PlayerData } from "@/entities/data/types";

const INVALID_FACTION_VALUES = new Set(["", "null", "neutral"]);

function cleanDisplayName(value?: string | null) {
  const trimmed = value?.trim();
  if (!trimmed || trimmed.toLowerCase() === "null") return null;
  return trimmed;
}

export function getPlayerFactionDisplayName(player: PlayerData) {
  return (
    cleanDisplayName(player.displayName) ??
    cleanDisplayName(player.flexibleDisplayName) ??
    player.faction
  );
}

/** Seats nobody named still carry their id: "p1", "Player p2". That is not a name. */
const UNNAMED_SEAT = /^(player\s+)?p?\d+$/i;

type NamedPlayer = Pick<PlayerData, "faction"> &
  Partial<Pick<PlayerData, "playerName" | "userName" | "displayName" | "flexibleDisplayName">>;

/** The name the person at this seat typed in the lobby, or null when the seat has none. */
export function getPersonName(player: Partial<NamedPlayer>): string | null {
  for (const value of [player.playerName, player.userName]) {
    const name = cleanDisplayName(value);
    if (name && !UNNAMED_SEAT.test(name)) return name;
  }
  return null;
}

/**
 * How a player is called in the Players tab, Objectives and the player areas: by name,
 * and by faction when the seat has no name. Decision windows name factions (`playerName` in
 * strategy/PlayerChip.tsx).
 */
export function getTableName(player: NamedPlayer): string {
  return (
    getPersonName(player) ??
    cleanDisplayName(player.displayName) ??
    cleanDisplayName(player.flexibleDisplayName) ??
    player.faction
  );
}

function hasAssignedFaction(
  player?: PlayerData | null,
): player is PlayerData {
  if (!player) return false;
  const factionValue =
    typeof player.faction === "string" ? player.faction.trim() : "";

  if (!factionValue) return false;
  return !INVALID_FACTION_VALUES.has(factionValue.toLowerCase());
}

export function filterPlayersWithAssignedFaction(playerData: PlayerData[]) {
  return playerData.filter(hasAssignedFaction);
}

/** What the place of an army is counted from: the hits it can take plus twice its average hits. */
export function armyValue(player: PlayerData): number {
  return (
    (player.spaceArmyHealth ?? 0) +
    (player.groundArmyHealth ?? 0) +
    (player.spaceArmyCombat ?? 0) * 2 +
    (player.groundArmyCombat ?? 0) * 2
  );
}

export function calculateArmyRankings(
  playerData: PlayerData[],
): Record<string, number> {
  const armyValues = playerData.map((player) => ({ faction: player.faction, totalValue: armyValue(player) }));

  armyValues.sort((a, b) => b.totalValue - a.totalValue);

  // Równa siła = to samo miejsce (1, 1, 3), a nie arbitralna kolejność.
  const rankings: Record<string, number> = {};
  armyValues.forEach((item, index) => {
    const prev = armyValues[index - 1];
    rankings[item.faction] =
      prev && Math.abs(prev.totalValue - item.totalValue) < 1e-9
        ? rankings[prev.faction]
        : index + 1;
  });

  return rankings;
}

/**
 * A promissory note's text with its owner filled in: "the <color> player"
 * names the faction holding that colour (or owning the note), falling back to
 * the colour itself when nobody at the table matches.
 */
export function resolvePromissoryNoteText(
  text: string,
  owner: { color?: string; faction?: string },
  players: PlayerData[] | undefined,
) {
  const player =
    players?.find((p) => owner.color && p.color === owner.color) ??
    players?.find((p) => owner.faction && p.faction === owner.faction);
  const name = player
    ? getPlayerFactionDisplayName(player)
    : owner.color || owner.faction || "";
  return text.replace(/<color>/g, name);
}
