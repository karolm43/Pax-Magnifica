import { TUTORIAL_TARGETS as T } from "../targets";
import { region, type Guide } from "./types";

/** A battle of the viewer: roll, assign hits, next round until it ends. */
export const spaceCombat: Guide = {
  id: "combat",
  title: "Your first battle",
  priority: 100,
  anyPage: true,
  active: (w) => !w.winner && w.inCombat,
  steps: [
    {
      text: "Roll for your units. A result equal to or above the combat value of a unit is a hit.",
      short: "Roll the dice",
      targets: () => [region(T.battleRoll)],
      done: (w) => w.combatRound > 1 || w.screen.includes(T.battleAssign) || !w.inCombat,
    },
    {
      text: "Click the units that take the hits, or press Auto, and confirm the losses. Sustain Damage absorbs one hit.",
      short: "Assign hits",
      targets: () => [region(T.battleAssign)],
      when: (w) => w.screen.includes(T.battleAssign),
      done: (w) => w.combatRound > 1 || !w.inCombat,
    },
    {
      text: "Rounds repeat until one side is gone or retreats. Then the window closes.",
      short: "Next round",
      targets: () => [region(T.battleRoll)],
      // The step waits while the round opens (Stand and fight / Announce retreat) - there is
      // nothing to roll then. It comes back for the roll, and completes when the battle ends.
      when: (w) => w.screen.includes(T.battleRoll),
      done: (w) => !w.inCombat,
    },
  ],
};
