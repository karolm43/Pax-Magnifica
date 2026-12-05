import { TUTORIAL_TARGETS as T } from "../targets";
import { region, type Guide } from "./types";

/** Production step: units, payment, build. */
export const production: Guide = {
  id: "production",
  title: "Build units",
  priority: 85,
  active: (w) =>
    !w.winner &&
    !w.setupPending &&
    w.phase === "action" &&
    w.myTurn &&
    w.tacticalStep === "PRODUCTION",
  steps: [
    {
      text: "Add the units you want with the plus buttons.",
      short: "Add your units",
      targets: () => [region(T.productionUnits)],
      done: (w) => w.productionCart > 0 || w.productionBuilt,
    },
    {
      text: "The planets that pay are chosen for you; click one to change that. Then press Produce.",
      short: "Press Produce",
      targets: () => [region(T.productionBuild), region(T.productionFunds)],
      when: (w) => w.productionCart > 0 || w.productionBuilt,
      done: (w) => w.productionBuilt,
    },
    {
      text: "Build more, or finish the action.",
      short: "Finish the action",
      targets: () => [region(T.productionFinish)],
      when: (w) => w.productionBuilt,
      done: (w) => w.tacticalStep !== "PRODUCTION",
    },
  ],
};
