import { TUTORIAL_TARGETS as T } from "../targets";
import { pickOr, region, type Guide } from "./types";

/** Another player's Strategy Card: follow it or not, then its choices. */
export const secondary: Guide = {
  id: "secondary",
  title: "Follow a Strategy Card?",
  priority: 95,
  anyPage: true,
  active: (w) =>
    !w.winner &&
    !w.setupPending &&
    w.windowOpen &&
    w.myDecision &&
    (w.following || w.screen.includes(T.secondaryAnswer)),
  steps: [
    {
      text: "Another player played this card. You may use its secondary ability: the window shows what it does and what it costs you.",
      short: "Follow or decline",
      targets: () => [region(T.secondaryAnswer)],
      done: (w) => w.following || !w.myDecision,
    },
    {
      text: "Make the choices of the ability and confirm them.",
      short: "Make the choices",
      targets: (w) => pickOr(w, T.decision),
      when: (w) => w.following,
      done: (w) => !w.myDecision,
    },
  ],
};
