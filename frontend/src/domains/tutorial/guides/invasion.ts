import { TUTORIAL_TARGETS as T } from "../targets";
import { pickOr, region, type Guide, type GuideWorld } from "./types";

const landed = (w: GuideWorld) =>
  w.invasionPhase === "GROUND_COMBAT" ||
  w.invasionPhase === "ESTABLISH" ||
  w.tacticalStep !== "INVASION";

/** Invasion step: choose a planet, land, ground combat. */
export const invasion: Guide = {
  id: "invasion",
  title: "Take a planet",
  priority: 88,
  anyPage: true,
  active: (w) =>
    !w.winner &&
    !w.setupPending &&
    w.phase === "action" &&
    w.myTurn &&
    w.tacticalStep === "INVASION",
  steps: [
    {
      // Landing is by clicking a highlighted planet on the map (T-0862: a simple landing
      // stages one unit per click; the ring follows what is really open, never only the map
      // that a window covers, T-0053).
      text: "Land ground forces: click a highlighted planet on the map, or a planet card in the invasion scene - each pick stages one unit of the armed type.",
      short: "Land ground forces",
      targets: (w) => pickOr(w, T.invasionLand),
      done: (w) => w.landing > 0 || landed(w),
    },
    {
      text: "Enough on the ground? This button lands them and takes the planet.",
      short: "Take the planet",
      targets: () => [region(T.invasionLand)],
      when: (w) => w.landing > 0,
      done: landed,
    },
    {
      text: "The planet is defended, so ground combat follows. Roll until one side is gone.",
      short: "Ground combat",
      // The roll once the battle runs, or the button that starts it.
      targets: () => [region(T.battleRoll), region(T.invasionFight)],
      when: (w) => w.invasionPhase === "GROUND_COMBAT",
      done: (w) => w.invasionPhase === "ESTABLISH" || w.tacticalStep !== "INVASION",
    },
  ],
};
