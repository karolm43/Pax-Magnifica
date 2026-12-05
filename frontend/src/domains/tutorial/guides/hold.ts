import { TUTORIAL_TARGETS as T } from "../targets";
import { region, type Guide } from "./types";

/**
 * Hold (RULES.md 53.7): a card whose window has passed can still be played in that earlier step,
 * as long as the list of earlier steps is still open (no dice, no draws, the same phase).
 */
export const hold: Guide = {
  id: "hold",
  title: "A missed moment",
  // The quietest guide of all: it only says where a card could still have been played.
  priority: 50,
  active: (w) =>
    !w.winner && !w.setupPending && !w.windowOpen && w.holdCards > 0 && !w.holdOpened,
  steps: [
    {
      text: "A card you hold could still be played in an earlier step: press Hold and pick that step.",
      short: "Press Hold",
      targets: () => [region(T.hold), region(T.hand)],
      done: (w) => w.holdOpened || w.holdCards === 0,
    },
  ],
};
