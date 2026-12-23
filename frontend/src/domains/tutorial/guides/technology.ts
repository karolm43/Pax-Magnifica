import { TUTORIAL_TARGETS as T } from "../targets";
import { region, type Guide } from "./types";

/**
 * Researching a technology: either an offer that asks the viewer (RULES.md 56) or the multi-step
 * primary of the Technology card (RULES.md 49.2), both answered in the technology tree.
 */
export const technology: Guide = {
  id: "technology",
  title: "A technology",
  priority: 94,
  anyPage: true,
  active: (w) => !w.winner && !w.setupPending && (w.researchOffer || w.pendingResearch),
  steps: [
    {
      text: "A technology is offered to you: open it, pick a card and press Research.",
      short: "Research a tech",
      targets: () => [region(T.technology), region(T.technologyTree), region(T.decision)],
      when: (w) => w.researchOffer,
      done: (w) => !w.researchOffer && !w.pendingResearch,
    },
    {
      text: "Pick a technology on the tree that its prerequisites and cost allow, then press Research.",
      short: "Pick a technology",
      targets: () => [region(T.technologyTree), region(T.technologyResearch)],
      when: (w) => w.pendingResearch,
      done: (w) => !w.researchOffer && !w.pendingResearch,
    },
  ],
};
