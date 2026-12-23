import { TUTORIAL_TARGETS as T } from "../targets";
import { region, type Guide } from "./types";

/**
 * A leader that unlocked (RULES.md 61): leaders lie on the Player tab and start locked until
 * their own condition is met; an unlocked leader can be used.
 */
export const leaders: Guide = {
  id: "leaders",
  title: "A leader unlocked",
  priority: 54,
  anyPage: true,
  active: (w) => !w.winner && !w.setupPending && w.leaderUnlocked,
  steps: [
    {
      text: "One of your leaders unlocked: open the Player tab and read what it does.",
      short: "Your leaders",
      targets: () => [region(T.factionSheet), region(T.mainTabs)],
      done: (w) => !w.leaderUnlocked,
    },
    {
      text: "Leaders start locked; meeting their own condition unlocks them, and the sheet shows which.",
      short: "Unlock conditions",
      targets: () => [region(T.factionSheet), region(T.mainTabs)],
      done: (w) => !w.leaderUnlocked,
    },
  ],
};
