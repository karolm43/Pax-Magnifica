import { getStrategyCardByInitiative } from "@/entities/lookup/strategyCards";
import type { GameState, PlayerData } from "@/entities/data/types";
import { getPlayerFactionDisplayName } from "@/entities/game/playerUtils";

/** Faction names too long for the narrow columns; every other one only loses its article. */
const SHORT: Record<string, string> = {
  saar: "Saar", ralnel: "Ral Nel", xxcha: "Xxcha", mahact: "Mahact", yssaril: "Yssaril", hacan: "Hacan", sol: "Sol",
  letnev: "Letnev", jolnar: "Jol-Nar", l1z1x: "L1Z1X", mentak: "Mentak", naalu: "Naalu", nekro: "Nekro", sardakk: "Sardakk N'orr",
  muaat: "Muaat", arborec: "Arborec", ghost: "Creuss", winnu: "Winnu", yin: "Yin", argent: "Argent Flight", empyrean: "Empyrean",
  naaz: "Naaz-Rokha", nomad: "Nomad", titans: "Titans of Ul", cabal: "Vuil'raith", deepwrought: "Deepwrought", keleres: "Keleres",
};

export function shortName(player: PlayerData): string {
  return SHORT[player.faction] ?? getPlayerFactionDisplayName(player).replace(/^The /, "");
}

export function phaseName(phase = ""): string {
  if (phase.startsWith("agenda")) return "Agenda phase";
  if (phase.startsWith("status")) return "Status phase";
  if (phase === "strategy") return "Strategy phase";
  if (phase === "finished") return "Game over";
  return phase === "action" ? "Action phase" : "Setup";
}

const STEPS: Record<string, string> = {
  "status.scoring": "Scoring", "status.homework": "Command tokens", "agenda.readyToFlip": "Ready", "agenda.whens": "Whens",
  "agenda.afters": "Afters", "agenda.voting": "Voting", "agenda.resolving": "Resolving",
};
const LIVE_STEPS: Record<string, string> = {
  SCORE_OBJECTIVES: "Scoring", REVEAL_OBJECTIVE: "New objective", REDISTRIBUTE: "Command tokens", REVEAL: "Agenda revealed", VOTE: "Voting", TIEBREAK: "Speaker decides the tie",
  COUNTED: "Votes counted", RESOLVED: "Resolving",
};

/** The step inside the status and agenda phases; the phase's own data knows it better than its name. */
export function phaseStep(state?: Pick<GameState, "phase" | "status" | "agendaPhase"> | null): string | undefined {
  const live = state?.status?.step ?? state?.agendaPhase?.step;
  return (live && LIVE_STEPS[live]) ?? STEPS[state?.phase ?? ""];
}

/** "Politics": the card's name as it is written in a sentence. */
export const cardName = (initiative: number) => getStrategyCardByInitiative(initiative)?.name ?? `${initiative}`;
