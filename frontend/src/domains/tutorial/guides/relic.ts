import { TUTORIAL_TARGETS as T } from "../targets";
import { region, type Guide } from "./types";

/**
 * Relic fragments (RULES.md 59.7): the Relics tab of the hand holds them, and "Forge relic" purges
 * three of one kind as a component action to gain one relic.
 */
export const relic: Guide = {
  id: "relic",
  title: "Relic fragments",
  priority: 53,
  active: (w) => !w.winner && !w.setupPending && w.fragmentGained,
  steps: [
    {
      text: "You gained relic fragments: they lie in the Relics tab of your hand.",
      short: "Relic fragments",
      targets: () => [region(T.handTabs), region(T.hand), region(T.forgeRelic)],
      done: (w) => !w.fragmentGained,
    },
    {
      text: "Forge relic purges three of one kind to gain a relic, and uses your action.",
      short: "Forge a relic",
      targets: () => [region(T.forgeRelic), region(T.hand)],
      done: (w) => !w.fragmentGained,
    },
  ],
};
