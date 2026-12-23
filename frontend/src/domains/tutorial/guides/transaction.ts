import { TUTORIAL_TARGETS as T } from "../targets";
import { region, type Guide } from "./types";

/**
 * A trade table (RULES.md 47.1b): each side puts its own items on the table, both press Ready and
 * the exchange happens at once; changing the table clears Ready.
 */
export const transaction: Guide = {
  id: "transaction",
  title: "A deal",
  priority: 96,
  anyPage: true,
  active: (w) => !w.winner && !w.setupPending && w.transactionPartner != null,
  steps: [
    {
      text: "Each side puts only its own things on the table; the other offer appears once they add it.",
      short: "Put it on the table",
      targets: () => [region(T.transactionSide), region(T.transactionTable)],
      done: (w) => w.transactionGiven || w.transactionPartner == null,
    },
    {
      text: "Both players press Ready; any change to the table clears it.",
      short: "Press Ready",
      targets: () => [region(T.transactionReady), region(T.transactionTable)],
      when: (w) => w.transactionGiven,
      done: (w) => w.transactionReady || w.transactionPartner == null,
    },
    {
      text: "The trade happens as soon as both sides are ready; wait for the other player.",
      short: "Wait for the partner",
      targets: () => [region(T.transactionReady), region(T.transactionTable)],
      when: (w) => w.transactionReady,
      done: (w) => w.transactionPartner == null,
    },
  ],
};
