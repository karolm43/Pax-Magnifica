import { TUTORIAL_TARGETS as T } from "../targets";
import { region, type Guide } from "./types";

/** A planet just taken opens exploration cards. */
export const exploration: Guide = {
  id: "exploration",
  title: "Explore a planet",
  priority: 89,
  anyPage: true,
  active: (w) => !w.winner && !w.setupPending && w.exploring,
  steps: [
    {
      text: "A planet that no other player controls is explored when you take it. Draw its card here.",
      short: "Draw the card",
      targets: () => [region(T.explorationDraw)],
      // A card drawn the moment the planet was taken (the usual case) skips the draw step.
      when: (w) => !w.screen.includes(T.explorationChoice),
      done: (w) => w.screen.includes(T.explorationChoice) || !w.exploring,
    },
    {
      text: "Read the card and choose how to resolve it.",
      short: "Resolve the card",
      targets: () => [region(T.explorationChoice)],
      when: (w) => w.screen.includes(T.explorationChoice),
      done: (w) => !w.exploring,
    },
  ],
};
