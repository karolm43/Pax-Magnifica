import { TUTORIAL_TARGETS as T } from "../targets";
import { region, type Guide } from "./types";

/**
 * A reaction window (RULES.md 54.10-54.12): the game pauses so that a card that fits can be played;
 * only the players it asks still have a decision there.
 */
export const reactions: Guide = {
  id: "reactions",
  title: "A reaction window",
  // A window that asks the viewer now goes before everything that only describes the phase.
  priority: 97,
  active: (w) => !w.winner && !w.setupPending && w.reactionWindow,
  steps: [
    {
      text: "You can react now: drag a fitting card from your hand, or press Pass in the bar.",
      short: "React or pass",
      targets: () => [region(T.reactionBanner)],
      done: (w) => !w.reactionWindow,
    },
    {
      text: "More time keeps the window open; Reactions, next to your actions, decides when you are asked.",
      short: "More time",
      targets: () => [region(T.reactionBanner), region(T.reactions)],
      done: (w) => !w.reactionWindow,
    },
  ],
};
