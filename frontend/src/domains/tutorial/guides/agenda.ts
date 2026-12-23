import { TUTORIAL_TARGETS as T } from "../targets";
import { planet, region, type Guide, type GuideTarget, type GuideWorld } from "./types";

/**
 * Agenda phase (RULES.md 51): the speaker reveals the top agenda, players vote in seat order with
 * the influence of their planets (the speaker last), the outcome with the most votes resolves and a
 * tie - or no vote at all - is decided by the speaker.
 */
const outcomeTargets = (w: GuideWorld): GuideTarget[] =>
  w.agendaPlanetVote
    ? // "Elect Planet": the outcome is chosen only on the board.
      [...w.agendaPickPlanets.map(planet), region(T.agendaMapPick)]
    : [region(T.agendaOutcomes)];

export const agenda: Guide = {
  id: "agenda",
  title: "Agenda phase",
  priority: 93,
  anyPage: true,
  active: (w) => !w.winner && !w.setupPending && w.agendaStep != null,
  steps: [
    {
      text: "The speaker reads the top agenda and presses Reveal agenda; everyone sees both outcomes.",
      short: "Reveal the agenda",
      targets: () => [region(T.agendaCard), region(T.agendaAction)],
      when: (w) => w.agendaStep === "REVEAL",
      done: (w) => w.agendaStep !== "REVEAL",
    },
    {
      // One click at a time: the outcome first, the planets next, the vote last.
      text: 'Choose an outcome; on a planet agenda press "Choose a planet on the map". Abstain is the button below.',
      short: "Choose the outcome",
      targets: outcomeTargets,
      when: (w) => w.agendaStep === "VOTE" && w.agendaVoter,
      done: (w) => w.agendaOutcomeChosen || w.agendaVoted,
    },
    {
      text: "Choose the planets that pay for your votes.",
      short: "Pick the planets",
      targets: () => [region(T.agendaPlanets)],
      when: (w) =>
        w.agendaStep === "VOTE" &&
        w.agendaVoter &&
        !w.agendaPlanetVote &&
        w.agendaVotePlanets > 0 &&
        w.agendaOutcomeChosen,
      done: (w) => w.agendaPlanetsPicked > 0 || w.agendaVoted,
    },
    {
      text: "Press Cast N votes.",
      short: "Cast your votes",
      targets: () => [region(T.agendaCast)],
      when: (w) =>
        w.agendaStep === "VOTE" &&
        w.agendaVoter &&
        (w.agendaPlanetVote || w.agendaVotePlanets === 0 || w.agendaPlanetsPicked > 0),
      done: (w) => w.agendaVoted || w.agendaStep !== "VOTE",
    },
    {
      text: "Waiting for the voter: the seats show the votes each player still holds. You may still trade or react.",
      short: "Wait for the vote",
      targets: () => [region(T.agendaSeats), region(T.agendaTrade), region(T.agendaCard)],
      when: (w) => w.agendaStep === "VOTE" && !w.agendaVoter,
      done: (w) => w.agendaStep !== "VOTE",
    },
    {
      text: 'A tie, or no votes at all: press the winning outcome (or "Choose a planet on the map").',
      short: "The speaker decides",
      targets: outcomeTargets,
      when: (w) => w.agendaStep === "TIEBREAK",
      done: (w) => w.agendaStep !== "TIEBREAK",
    },
    {
      text: "The votes are counted: press Resolve the outcome.",
      short: "Resolve the outcome",
      targets: () => [region(T.agendaAction)],
      when: (w) => w.agendaStep === "COUNTED",
      done: (w) => w.agendaStep !== "COUNTED",
    },
    {
      text: "The outcome is in effect: a law with For or Elect stays in play. The phase ends by itself once nothing is pending.",
      short: "The result",
      targets: () => [region(T.agendaLaws), region(T.agendaCard), region(T.agendaAction)],
      when: (w) => w.agendaStep === "RESOLVED" || w.agendaStep === "COMPLETE",
      done: (w) => w.agendaStep == null,
    },
  ],
};
