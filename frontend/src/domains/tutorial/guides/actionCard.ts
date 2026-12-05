import { TUTORIAL_TARGETS as T } from "../targets";
import { pickOr, region, type Guide } from "./types";

/** An action card the viewer may play on their turn. */
export const actionCard: Guide = {
  id: "action-card",
  title: "Play an action card",
  priority: 55,
  active: (w) =>
    !w.winner &&
    !w.setupPending &&
    w.phase === "action" &&
    w.myTurn &&
    !w.passed &&
    !w.inCombat &&
    w.activeSystem == null &&
    ((w.actionCardPlayable && !w.tookAction) || w.actionCardPlayed),
  steps: [
    {
      text: "You can play a marked card now. Click it to read it, then drag it onto the play zone above your hand.",
      short: "Drag the card",
      targets: () => [region(T.playableCard)],
      done: (w) => w.actionCardPlayed,
    },
    {
      text: "Do what the card asks for. If it was your action, press End turn.",
      short: "Do what it says",
      targets: (w) => (w.tookAction && !w.pick ? [region(T.endTurn)] : pickOr(w, T.decision)),
      when: (w) => w.actionCardPlayed,
      done: (w) => w.actionCardPlayed && !w.myTurn,
    },
  ],
};
