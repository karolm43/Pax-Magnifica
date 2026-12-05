import { TUTORIAL_TARGETS as T } from "../targets";
import { pickOr, region, type Guide } from "./types";

/** A choice on the board: a window holds the map and waits for a click on a marked place. */
export const boardChoice: Guide = {
  id: "board-choice",
  title: "A choice on the board",
  priority: 60,
  active: (w) =>
    !w.winner &&
    !w.setupPending &&
    w.pick != null &&
    w.pick.systems.length + w.pick.planets.length > 0,
  steps: [
    {
      text: "The game waits for a click on the board. Click one of the marked places.",
      short: "Click a marked place",
      targets: (w) => pickOr(w),
      done: (w) => w.pick == null || w.pick.selected,
    },
    {
      text: "Confirm your choice in the window, or click another place to change it.",
      short: "Confirm",
      targets: () => [region(T.decision)],
      when: (w) => w.pick?.selected === true,
      done: (w) => w.pick == null,
    },
  ],
};
