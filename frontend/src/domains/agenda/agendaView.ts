/*
 * Rules-facing view of the agenda phase (RULES.md 51), pure and without React: the seat state in
 * the chamber, real and possible votes, voting order, the places of the half circle, outcome colours
 * and kinds, the current ballot and the one sentence that says what happens now.
 * The client computes no result - every total and outcome still comes from the backend.
 */
import type { ComponentKind } from "@/domains/cards/components/ComponentInfo";
import type { AgendaPhaseData, AgendaVoter } from "@/entities/data/types";
import { isPlanetAgenda } from "./AgendaMapPick";

export const MAX_SEATS_PER_PLAYER = 40;

/** Result colours: For green, Against red, every other outcome from this palette in order. */
export const OUTCOME_PALETTE = [
  "#60a5fa",
  "#f59e0b",
  "#c084fc",
  "#2dd4bf",
  "#f472b6",
  "#a3e635",
  "#fb923c",
  "#94a3b8",
];

/** More outcomes than this do not fit beside the card at once. */
export const LONG_LIST = 12;

export type SeatState = "voted" | "abstained" | "blocked" | "now" | "waiting";
export type SeatPlace = { side: "left" | "right"; up: number; inset: number };

/** Voting order from the engine unchanged; Hack Election Ω seats the player right after the speaker. */
export function votingOrder(agenda: AgendaPhaseData): string[] {
  if (agenda.voteOrder.length > 0) return agenda.voteOrder;
  return agenda.speakerId ? [agenda.speakerId] : [];
}

function clampSeats(n: number): number {
  return Math.min(MAX_SEATS_PER_PLAYER, Math.max(0, n));
}

export function seatState(agenda: AgendaPhaseData, id: string): SeatState {
  if (agenda.votes[id]) return "voted";
  if (agenda.abstained.includes(id)) return "abstained";
  if (agenda.blocked.includes(id)) return "blocked";
  if (agenda.step === "VOTE" && agenda.currentVoter === id) return "now";
  return "waiting";
}

/**
 * Votes a voter can bring: available influence plus extra votes (conditional extras only when
 * there is at least one ready vote, unconditional ones always).
 */
export function voterSeats(voter: AgendaVoter | undefined): number {
  if (!voter) return 0;
  const ordinary = voter.available + (voter.tradeGoodsVotes ?? 0) + (voter.commoditiesVotes ?? 0);
  const extra = ordinary > 0 ? (voter.extraIfVoting ?? voter.extra) : voter.extra;
  return ordinary + extra;
}

/** Seats a player really holds: the cast vote, otherwise the voter's available + extra votes. */
export function realVotes(agenda: AgendaPhaseData, id: string): number {
  const vote = agenda.votes[id];
  if (vote) return clampSeats(vote.votes);
  return clampSeats(voterSeats(agenda.voters[id]));
}

/** Ordinary votes of the current ballot: picked planets' influence plus trade goods spent. */
export function ordinaryBallotVotes(voter: AgendaVoter, picked: string[], tgSpent: number): number {
  return (
    voter.planets
      .filter((p) => picked.includes(p.planet))
      .reduce((n, p) => n + p.influence, 0) + tgSpent
  );
}

/**
 * Predictive Intelligence votes: only when wanted, ready, and on top of ordinary votes
 * (RULES.md 57); never a vote source alone.
 */
export function predictiveBallotVotes(
  voter: AgendaVoter,
  wanted: boolean,
  ordinary: number,
): number {
  return wanted && voter.predictive.ready && ordinary > 0 ? voter.predictive.votes : 0;
}

/**
 * Seats shown as possible until the player votes: Predictive Intelligence (+3, player's choice)
 * on top of ordinary seats (RULES.md 57), capped by the seats the player can still fill and
 * hidden once the vote is in.
 */
export function possibleVotes(agenda: AgendaPhaseData, id: string): number {
  const state = seatState(agenda, id);
  if (state === "voted" || state === "abstained" || state === "blocked") return 0;
  const voter = agenda.voters[id];
  if (!voter) return 0;
  // Executive Order trade goods and Xander's commodities are ordinary votes too.
  const ordinarySeats =
    voter.available + (voter.tradeGoodsVotes ?? 0) + (voter.commoditiesVotes ?? 0);
  const votes = Math.max(0, predictiveBallotVotes(voter, true, ordinarySeats));
  return Math.min(MAX_SEATS_PER_PLAYER - realVotes(agenda, id), votes);
}

/**
 * The benches of the half circle: voting order runs from the bottom left over the card to the
 * bottom right (the speaker). `up` is the height (0 floor, 1 top) and `inset` how far the arc has
 * moved towards the middle there (0..1).
 */
export function seatPlaces(count: number): SeatPlace[] {
  const left = Math.ceil(count / 2);
  return Array.from({ length: count }, (_, i) => {
    const onLeft = i < left;
    const onSide = onLeft ? left : count - left;
    const fromFloor = onLeft ? i : count - 1 - i;
    const up = (fromFloor + 0.5) / onSide;
    return { side: onLeft ? "left" : "right", up, inset: 1 - Math.sqrt(1 - up * up) };
  });
}

/** A long list shows the outcomes with votes first; short lists keep the engine's order. */
export function outcomesInView(agenda: AgendaPhaseData, selected: string | null): string[] {
  if (agenda.outcomes.length <= LONG_LIST) return agenda.outcomes;
  const weight = (o: string) =>
    (agenda.totals[o] ?? 0) * 2 + (o === selected ? 1 : 0);
  return [...agenda.outcomes].sort((a, b) => weight(b) - weight(a));
}

/** Votes the whole chamber holds: cast ones and those still to spend. The bars are a share of it. */
export function chamberVotes(agenda: AgendaPhaseData): { cast: number; left: number } {
  const cast = Object.values(agenda.totals).reduce((a, b) => a + b, 0);
  const left = votingOrder(agenda)
    .filter((id) => !["voted", "abstained", "blocked"].includes(seatState(agenda, id)))
    .reduce((n, id) => n + realVotes(agenda, id), 0);
  return { cast, left };
}

export type ResultStamp = { word: string; detail: string | null; tone: "for" | "against" | "elect" | "void" };

/** The Council's result stamp once the agenda is resolved; null in every other step. */
export function resultStamp(
  agenda: AgendaPhaseData,
  labelOf: (outcome: string) => string,
): ResultStamp | null {
  if (agenda.step !== "RESOLVED") return null;
  const last = agenda.history[agenda.history.length - 1];
  const outcome = agenda.resolvedOutcome;
  if (!outcome) {
    if (last?.vetoed) return { word: "Vetoed", detail: null, tone: "void" };
    return { word: "Discarded", detail: "without effect", tone: "void" };
  }
  const detail = agenda.decidedBySpeaker ? "chosen by the speaker" : null;
  if (outcome === "for") return { word: "Passed", detail, tone: "for" };
  if (outcome === "against") return { word: "Rejected", detail, tone: "against" };
  const word = agenda.kind === "manual" ? "Resolved" : "Elected";
  return { word, detail: [labelOf(outcome), detail].filter(Boolean).join(" · "), tone: "elect" };
}
/** Colour of an outcome (For green, Against red, the rest from the palette in order). */
export function outcomeColor(agenda: AgendaPhaseData, outcome: string): string {
  if (outcome === "for") return "#4ade80";
  if (outcome === "against") return "#f87171";
  const rest = agenda.outcomes.filter((o) => o !== "for" && o !== "against");
  const idx = Math.max(0, rest.indexOf(outcome));
  return OUTCOME_PALETTE[idx % OUTCOME_PALETTE.length] ?? "#94a3b8";
}

/** The component behind an outcome (planet, law, objective, strategy card) or null. */
export function outcomeKind(agenda: AgendaPhaseData): ComponentKind | null {
  switch (agenda.kind) {
    case "planet":
    case "planet_non_home":
    case "planet_non_home_not_mecatol":
      return "planet";
    case "law":
      return "agenda";
    case "secret_objective":
    case "public_objective":
      return "objective";
    case "strategy_card":
      return "strategy";
    // PAX Publicize Weapon Schematics elects a unit upgrade; the outcome IS a technology id.
    case "owned_unit_upgrade":
      return "tech";
    default:
      return null;
  }
}

/** Trade goods a voter may spend as votes (Executive Order), plus Xander's commodities. */
export function tradeGoodVoteMax(voter: AgendaVoter, useCommodities: boolean): number {
  return (voter.tradeGoodsVotes ?? 0) + (useCommodities ? (voter.commoditiesVotes ?? 0) : 0);
}

/** Votes of the current ballot: picked planets' influence, extra, Predictive Intelligence, trade goods. */
export function ballotVotes(
  voter: AgendaVoter,
  picked: string[],
  usePredictive: boolean,
  tgSpent: number,
): number {
  if (voter.singleVote) return 1;
  const ordinary = ordinaryBallotVotes(voter, picked, tgSpent);
  const predictive = predictiveBallotVotes(voter, usePredictive, ordinary);
  const base = ordinary + predictive;
  // Conditional extra votes (Argent Zeal, ...) need at least one ordinary vote; unconditional
  // ones (PAX Miscount Disclosed) apply even to an empty ballot.
  const extra = base > 0 ? (voter.extraIfVoting ?? voter.extra) : voter.extra;
  return base + extra;
}

/** The "of N available" number under the ballot. */
export function availableBallotVotes(voter: AgendaVoter, tgMax: number): number {
  const ordinary = voter.available + tgMax;
  const predictive = predictiveBallotVotes(voter, true, ordinary);
  return ordinary + (voter.extraIfVoting ?? voter.extra) + predictive;
}

export type CastBlocker = "busy" | "reaction" | "no-outcome" | "no-votes" | "bound-outcome";

/** Why the Cast button is disabled; null when the vote can be cast. */
export function castBlockReason(input: {
  selected: string | null;
  votes: number;
  busy: boolean;
  required: string | null;
  /** Label of the open reaction pause; the engine refuses votes until it closes (RULES.md 54.10). */
  reactionLabel?: string | null;
}): CastBlocker | null {
  if (input.busy) return "busy";
  if (input.reactionLabel) return "reaction";
  if (input.selected == null || input.selected === "") return "no-outcome";
  if (input.votes <= 0) return "no-votes";
  if (input.required && input.selected !== input.required) return "bound-outcome";
  return null;
}

/** The same reason in words, shown under the disabled button; null when it needs none. */
export function castBlockText(
  reason: CastBlocker | null,
  {
    planetPick,
    requiredLabel,
  }: { planetPick: boolean; requiredLabel: string | null },
): string | null {
  switch (reason) {
    case "reaction":
      // One line: the banner in the status row above names the window (the foot must not grow).
      return "The vote opens after the reactions.";
    case "no-outcome":
      return planetPick ? "Choose a planet on the map first." : "Choose an outcome first.";
    case "no-votes":
      return "Exhaust at least one planet to vote.";
    case "bound-outcome":
      return `You must vote for ${requiredLabel ?? "the bound outcome"}.`;
    default:
      return null;
  }
}

/** The cast button reads as one sentence: "Cast 7 votes: For". */
export function castLabel(votes: number, outcomeName: string | null): string {
  return `Cast ${votes} ${votes === 1 ? "vote" : "votes"}${outcomeName ? `: ${outcomeName}` : ""}`;
}

/** Whom the table waits for in this step (the speaker, the voter or the rider chooser). */
export function stepActor(agenda: AgendaPhaseData): string | null {
  switch (agenda.step) {
    case "VOTE":
      return agenda.unresolvable ? agenda.speakerId : agenda.currentVoter;
    case "RESOLVED":
      return agenda.riderChoice?.player ?? agenda.speakerId;
    default:
      return agenda.speakerId;
  }
}

/** What the voter has to do, in the order it is done. */
function voteSentence(agenda: AgendaPhaseData): string {
  const single = agenda.currentVoter ? agenda.voters[agenda.currentVoter]?.singleVote : false;
  const where = isPlanetAgenda(agenda.kind) ? "a planet on the map" : "an outcome";
  return single
    ? `You vote: choose ${where}, then cast your 1 vote.`
    : `You vote: choose ${where}, then the planets to exhaust.`;
}

/**
 * Steps whose action the engine refuses during an open reaction pause (RULES.md 54.10):
 * VOTE (cast/abstain, `core/agenda_phase.py:573,647`) and RESOLVED while a rider order is
 * pending (`core/agenda_riders.py:169`). Reveal, tiebreak, confirm, continue and next phase
 * are not gated (`core/agenda_phase.py:764,780,991`, `core/turn_flow.py:620`).
 */
export function reactionBlocksStep(agenda: AgendaPhaseData): boolean {
  return (
    agenda.step === "VOTE" ||
    (agenda.step === "RESOLVED" && agenda.riderChoice != null)
  );
}

/** One sentence: what happens now, and whom the table waits for when it is not you. */
export function stepSentence(
  agenda: AgendaPhaseData,
  {
    actsNow,
    nameOf,
    reactionLabel,
  }: { actsNow: boolean; nameOf: (id: string) => string; reactionLabel?: string | null },
): string {
  // The protective pause (RULES.md 54.10): only the actions the engine really blocks say so.
  if (reactionLabel && reactionBlocksStep(agenda)) {
    return agenda.step === "VOTE"
      ? `Reaction window: ${reactionLabel} - the vote starts when it closes.`
      : `Reaction window: ${reactionLabel} - the rider order waits for it to close.`;
  }
  const actor = stepActor(agenda);
  const who = actor ? nameOf(actor) : "the speaker";
  const wait = (what: string) => `Waiting for ${who} ${what}.`;
  switch (agenda.step) {
    case "REVEAL":
      return actsNow
        ? `You reveal agenda ${agenda.agendaNumber}.`
        : wait(`to reveal agenda ${agenda.agendaNumber}`);
    case "VOTE":
      if (agenda.unresolvable) {
        return actsNow ? "Discard this agenda and reveal another." : wait("to discard the unresolvable agenda");
      }
      return actsNow ? voteSentence(agenda) : wait("to vote");
    case "TIEBREAK":
      return `${Object.values(agenda.totals).some((n) => n > 0) ? "Tie for the most votes." : "No votes were cast."} ${
        actsNow ? "You decide which outcome resolves." : wait("to decide the outcome")
      }`;
    case "COUNTED":
      return actsNow ? "The votes are counted. Resolve the outcome once nobody reacts." : wait("to resolve the outcome");
    case "RESOLVED":
      if (agenda.riderChoice) {
        return actsNow ? "Choose the order your riders resolve." : wait("to order their riders");
      }
      return actsNow ? "The outcome is in effect. Continue when everyone has made their choices." : wait("to continue");
    case "COMPLETE":
      return "The agenda phase ends by itself — a new round begins.";
  }
}
