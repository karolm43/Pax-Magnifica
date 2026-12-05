import { TUTORIAL_TARGETS as T } from "../targets";
import { region, type Guide } from "./types";

/** Passing: worth a word only once the tactic pool is empty (nothing left to activate with). */
export const passing: Guide = {
  id: "passing",
  title: "Pass",
  priority: 75,
  active: (w) =>
    !w.winner &&
    !w.setupPending &&
    w.phase === "action" &&
    w.myTurn &&
    w.myCardPicked &&
    w.myCardPlayed &&
    !w.inCombat &&
    !w.windowOpen &&
    w.activeSystem == null &&
    w.tacticTokens === 0 &&
    // The pass confirmation dialog is the moment its "Yes, pass" is the button to press.
    (w.passed || !w.tookAction || w.screen.includes(T.passConfirm)),
  steps: [
    {
      text: "Pass when there is nothing left you want to do: you take no more turns in this phase.",
      short: "Pass",
      // The confirmation dialog follows; its own "Yes, pass" is the button to press then.
      targets: () => [region(T.passConfirm), region(T.pass)],
      done: (w) => w.passed,
    },
    {
      text: "Press End turn to hand over.",
      short: "End turn",
      targets: () => [region(T.endTurn)],
      when: (w) => w.passed,
      done: (w) => !w.myTurn,
    },
  ],
};
