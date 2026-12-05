import { TUTORIAL_TARGETS as T } from "../targets";
import { pickOr, region, type Guide } from "./types";

/** Action phase: play the Strategy Card, resolve its primary ability, hand over. */
export const strategicAction: Guide = {
  id: "strategic-action",
  title: "Your first strategic action",
  priority: 65,
  active: (w) =>
    !w.winner &&
    !w.setupPending &&
    w.phase === "action" &&
    w.myTurn &&
    !w.passed &&
    !w.inCombat &&
    w.myCardPicked &&
    (!w.tookAction || w.myCardPlayed) &&
    w.activeSystem == null,
  steps: [
    {
      text: "Point at your Strategy Card and press Play to use its primary ability. This is your action for the turn.",
      short: "Play the card",
      targets: () => [region(T.ownStrategyCard)],
      done: (w) => w.myCardPlayed,
    },
    {
      text: "Make the choices your card asks for.",
      short: "Make the choices",
      targets: (w) => pickOr(w, T.decision),
      when: (w) => w.pendingStrategy,
      done: (w) => w.myCardPlayed && !w.pendingStrategy,
    },
    {
      text: "The others may now use the secondary ability. Then press End turn.",
      short: "End turn",
      // A window on screen (the secondary question) is what holds the player then.
      targets: (w) => [region(w.windowOpen ? T.decision : T.endTurn)],
      when: (w) => w.myCardPlayed && !w.pendingStrategy,
      done: (w) => w.myCardPlayed && !w.myTurn,
    },
  ],
};
