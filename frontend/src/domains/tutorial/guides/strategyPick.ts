import { TUTORIAL_TARGETS as T } from "../targets";
import { region, type Guide } from "./types";

/** Strategy phase: the viewer's own Strategy Card pick, one card at a time. */
export const strategyPick: Guide = {
  id: "strategy-pick",
  title: "Pick a Strategy Card",
  priority: 90,
  active: (w) =>
    !w.winner && !w.setupPending && w.phase === "strategy" && w.myTurn && !w.myCardPicked,
  steps: [
    {
      text: "Click a card to read it. The primary ability is yours, the secondary one is for the others.",
      short: "Read the card",
      targets: () => [region(T.strategyCardChoice)],
      done: (w) => w.cardRead || w.myCardPicked,
    },
    {
      text: "Press Confirm choice in the window of the card you want. Lower numbers act first.",
      short: "Confirm a card",
      targets: () => [region(T.strategyCardChoice)],
      done: (w) => w.myCardPicked,
    },
  ],
};
