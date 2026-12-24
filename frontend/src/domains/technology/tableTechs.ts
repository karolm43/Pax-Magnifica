import { techs } from "@/entities/data/tech";
import type { PlayerData } from "@/entities/data/types";
import { getTechData, newestPrintings } from "@/entities/lookup/tech";
import { COLUMNS, layoutColumns, unitUpgrades, type TechColor, type TreeTech } from "./techModel";

const PREREQ_COLOR: Record<string, TechColor> = { B: "PROPULSION", G: "BIOTIC", Y: "CYBERNETIC", R: "WARFARE" };

export type TechOwner = { player: PlayerData; exhausted: boolean };
export type TableTech = TreeTech & { owners: TechOwner[] };

function treeTech(id: string): TreeTech | null {
  const tech = getTechData(id);
  if (!tech) return null;
  return {
    id,
    name: tech.name,
    color: COLUMNS.find((c) => tech.types.includes(c.color))?.color ?? null,
    unitUpgrade: tech.types.includes("UNITUPGRADE"),
    faction: tech.faction ?? null,
    prerequisites: [...(tech.requirements ?? "")].flatMap((letter) => PREREQ_COLOR[letter] ?? []),
  };
}

/** The technologies any faction can research, one printing of each card, in the order of the tree. */
export function genericTechs(): TreeTech[] {
  const all = newestPrintings(techs.filter((tech) => !tech.faction)).flatMap((tech) => treeTech(tech.alias) ?? []);
  const grid = layoutColumns(all);
  return [...COLUMNS.flatMap((c) => grid[c.color].flat()), ...unitUpgrades(all)];
}

/**
 * Every technology of this game with who has it: the generic ones, the faction technologies of the seated players and
 * whatever else somebody holds (a relic's technology). Public facts only: the lists of `web-data`.
 */
export function tableTechs(players: PlayerData[]): TableTech[] {
  const rows = new Map(genericTechs().map((row) => [row.id, row]));
  for (const id of players.flatMap((p) => [...(p.factionTechs ?? []), ...(p.notResearchedFactionTechs ?? []), ...(p.techs ?? [])])) {
    const row = rows.has(id) ? null : treeTech(id);
    if (row) rows.set(id, row);
  }
  return [...rows.values()].map((row) => ({
    ...row,
    owners: players
      .filter((player) => player.techs?.includes(row.id))
      .map((player) => ({ player, exhausted: player.exhaustedTechs?.includes(row.id) ?? false })),
  }));
}
