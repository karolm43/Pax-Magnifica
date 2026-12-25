import { TUTORIAL_TARGETS as T } from "../targets";
import { region, type Guide } from "./types";

/**
 * Status phase (RULES.md 41.2): scoring goes player by player in initiative order, the speaker
 * reveals the next public objective (active player of that step), then everyone
 * splits all command tokens, and once nothing is pending the phase ends by itself (T-0276: no
 * speaker button, the Strategy Cards go back to the table on their own).
 */
export const status: Guide = {
  id: "status",
  title: "Status phase",
  priority: 92,
  active: (w) =>
    !w.winner && !w.setupPending && w.phase.startsWith("status") && w.statusStep != null,
  steps: [
    {
      text: "Score an objective you meet now, or press Score nothing (Done scoring once you scored).",
      short: "Score, or Score nothing",
      // The buttons of the objectives the viewer can score now; none: the one that ends the step.
      targets: (w) => [region(w.statusScoreable ? T.statusScore : T.statusFinish)],
      when: (w) => w.statusStep === "SCORE_OBJECTIVES" && w.myTurn,
      done: (w) => w.statusScored || w.statusStep !== "SCORE_OBJECTIVES",
    },
    {
      text: "One player scores at a time, in initiative order; the panel says whose turn it is.",
      short: "Wait for your turn",
      targets: () => [region(T.statusPanel), region(T.objectives)],
      when: (w) => w.statusStep === "SCORE_OBJECTIVES" && !w.myTurn && !w.statusScored,
      done: (w) => w.statusStep !== "SCORE_OBJECTIVES",
    },
    {
      text: "You have scored; the others are still scoring, one at a time.",
      short: "Others still scoring",
      targets: () => [region(T.statusPanel)],
      when: (w) => w.statusStep === "SCORE_OBJECTIVES" && !w.myTurn && w.statusScored,
      done: (w) => w.statusStep !== "SCORE_OBJECTIVES",
    },
    {
      text: "You are the speaker: press Reveal to turn the new public objective over for everybody.",
      short: "Reveal the objective",
      targets: () => [region(T.statusReveal)],
      when: (w) => w.statusStep === "REVEAL_OBJECTIVE" && w.myTurn,
      done: (w) => w.statusStep !== "REVEAL_OBJECTIVE",
    },
    {
      text: "The speaker reveals the new public objective; it turns over for everybody at once.",
      short: "Speaker reveals",
      targets: () => [region(T.statusPanel)],
      when: (w) => w.statusStep === "REVEAL_OBJECTIVE" && !w.myTurn,
      done: (w) => w.statusStep !== "REVEAL_OBJECTIVE",
    },
    {
      text: "Read the new public objective, then press Continue. It closes only on your screen.",
      short: "Read, then Continue",
      targets: () => [region(T.statusContinue)],
      when: (w) => w.statusStep === "READ_OBJECTIVE",
      done: (w) => w.statusStep !== "READ_OBJECTIVE",
    },
    {
      // All tokens may be moved (Hyper Metabolism adds more): nothing here counts them.
      text: "Split all your command tokens with the steppers, then press Confirm.",
      short: "Split tokens, Confirm",
      targets: () => [region(T.statusTokens), region(T.statusConfirm)],
      when: (w) => w.statusStep === "REDISTRIBUTE",
      done: (w) => w.statusStep !== "REDISTRIBUTE" || w.statusTokensDone,
    },
    {
      text: "Everyone is ready: the phase ends by itself once nothing is pending - no button to press.",
      short: "Phase ends by itself",
      targets: () => [region(T.statusPanel)],
      when: (w) => w.statusStep === "COMPLETE",
      done: (w) => !w.phase.startsWith("status"),
    },
  ],
};
