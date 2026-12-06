import { getAgenda } from "@/entities/lookup/agendas";
import { getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import { getTechData } from "@/entities/lookup/tech";
import {
  prettifyId,
  resolvePlanetName,
} from "@/domains/game-shell/components/GameEventPanel/eventFormatting";

/**
 * Full name of an agenda outcome for its ``kind`` (``core/agenda_phase.candidate_outcomes``):
 * For/Against, a player (``nameOf``), a planet, a strategy card, a law - never a raw id. Shared by
 * the agenda window and the binding vote deal term (RULES.md 47.7).
 */
export function outcomeLabel(
  agenda: { kind: string },
  outcome: string,
  nameOf: (id: string) => { name: string },
): string {
  switch (agenda.kind) {
    case "for_against":
      return outcome === "for" ? "For" : "Against";
    case "player":
    case "player_techs":
      return nameOf(outcome).name;
    case "player_or_against":
      return outcome === "against" ? "Against" : nameOf(outcome).name;
    case "planet":
    case "planet_non_home":
    case "planet_non_home_not_mecatol":
      return resolvePlanetName(outcome);
    case "strategy_card": {
      const n = Number(outcome);
      return getStrategyCardByInitiative(n)?.name ?? `Strategy ${outcome}`;
    }
    case "law":
      return getAgenda(outcome)?.name ?? prettifyId(outcome);
    case "owned_unit_upgrade":
      // PAX Publicize Weapon Schematics: the elected outcome is a technology id.
      return getTechData(outcome)?.name ?? prettifyId(outcome);
    default:
      return prettifyId(outcome);
  }
}
