import { TUTORIAL_TARGETS as T } from "../targets";
import { region, system, type Guide, type GuideWorld } from "./types";

/** The action has left its first two steps (or there was nothing to move). */
const pastMovement = (w: GuideWorld) =>
  w.activeSystem != null &&
  w.tacticalStep != null &&
  w.tacticalStep !== "ACTIVATION" &&
  w.tacticalStep !== "MOVEMENT";

/** Action phase: the viewer's own tactical action, from the token to the tactical window. */
export const tacticalAction: Guide = {
  id: "tactical-activation",
  title: "Your first tactical action",
  priority: 70,
  active: (w) =>
    !w.winner &&
    !w.setupPending &&
    w.phase === "action" &&
    w.myTurn &&
    !w.passed &&
    !w.inCombat &&
    (w.activeSystem != null || !w.tookAction),
  steps: [
    {
      text: "Drag a command token from your tactic pool onto the system where you want to act, or press Activate system and click it, then choose Activate system in the menu.",
      short: "Activate a system",
      targets: () => [region(T.activateSystem), region(T.tacticPool)],
      done: (w) => w.activeSystem != null,
    },
    {
      text: "Bring ships in: drag them onto the active system, or click a marked system and choose them there.",
      short: "Move ships in",
      // With nothing in reach, the active system itself is where the ships have to come from.
      targets: (w) =>
        w.sources.length > 0
          ? w.sources.map(system)
          : w.activeSystem
            ? [system(w.activeSystem)]
            : [region(T.tacticalNext)],
      done: (w) => w.moving || w.moved || pastMovement(w),
    },
    {
      text: "This ship has room. Right-click fighters or ground forces in the same system to take them along.",
      short: "Take cargo along",
      // The strip at the pointer, and the ship's system while the strip is not drawn yet.
      targets: (w) =>
        w.activeSystem ? [region(T.cargoStrip), system(w.activeSystem)] : [region(T.cargoStrip)],
      when: (w) => w.canCargo,
      done: (w) => w.cargoHeld && !w.canCargo,
    },
    {
      text: "Dropped ships wait in the flight plan, also from several systems. Press Fly once to send them all.",
      short: "Press Fly",
      targets: () => [region(T.tacticalNext)],
      when: (w) => w.moving || w.moved,
      done: (w) => w.moved || pastMovement(w),
    },
    {
      text: "This button always leads to the next step: combat, invasion, production, the end of the action.",
      short: "Next step",
      targets: () => [region(T.tacticalNext)],
      when: (w) => w.moved,
      done: pastMovement,
    },
  ],
};
