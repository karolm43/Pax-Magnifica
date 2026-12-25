/*
 * The rules-facing view of the agenda phase: seats, votes, order, colours and the sentence of
 * the step. The window only renders what these functions return (RULES.md 51).
 */
import { describe, expect, it } from "vitest";
import type { AgendaPhaseData, AgendaVoter } from "@/entities/data/types";
import {
  LONG_LIST,
  MAX_SEATS_PER_PLAYER,
  availableBallotVotes,
  ballotVotes,
  castBlockReason,
  castBlockText,
  castLabel,
  chamberVotes,
  outcomeColor,
  outcomeKind,
  outcomesInView,
  possibleVotes,
  reactionBlocksStep,
  realVotes,
  resultStamp,
  seatPlaces,
  seatState,
  stepActor,
  stepSentence,
  tradeGoodVoteMax,
  votingOrder,
} from "./agendaView";

function voter(over: Partial<AgendaVoter> = {}): AgendaVoter {
  return {
    planets: [
      { planet: "mr", influence: 6, exhausted: false },
      { planet: "jord", influence: 2, exhausted: true },
    ],
    available: 6,
    total: 8,
    extra: 0,
    predictive: { owned: false, ready: false, votes: 0 },
    ...over,
  };
}

function make(over: Partial<AgendaPhaseData> = {}): AgendaPhaseData {
  return {
    step: "VOTE",
    agendaNumber: 1,
    totalAgendas: 2,
    card: null,
    kind: "for_against",
    outcomes: ["for", "against"],
    unresolvable: false,
    speakerId: "p1",
    voteOrder: ["p2", "p1"],
    currentVoter: "p2",
    votes: {},
    abstained: [],
    blocked: [],
    tied: [],
    totals: {},
    resolvedOutcome: null,
    decidedBySpeaker: false,
    voters: {},
    history: [],
    lawsInPlay: {},
    deckSize: 10,
    deckSeeded: true,
    discardSize: 0,
    ...over,
  };
}

describe("voting order and the state of a seat", () => {
  it("keeps the engine order and falls back to the speaker alone", () => {
    expect(votingOrder(make())).toEqual(["p2", "p1"]);
    expect(votingOrder(make({ voteOrder: [] }))).toEqual(["p1"]);
    expect(votingOrder(make({ voteOrder: [], speakerId: null }))).toEqual([]);
  });

  it("reads voted, abstained, blocked, voting now and waiting", () => {
    const votes = { p1: { outcome: "for", votes: 3, planets: [] } };
    expect(seatState(make({ votes }), "p1")).toBe("voted");
    expect(seatState(make({ abstained: ["p3"] }), "p3")).toBe("abstained");
    expect(seatState(make({ blocked: ["p4"] }), "p4")).toBe("blocked");
    expect(seatState(make(), "p2")).toBe("now");
    expect(seatState(make({ currentVoter: null }), "p2")).toBe("waiting");
    // "now" belongs to the VOTE step only.
    expect(seatState(make({ step: "TIEBREAK" }), "p2")).toBe("waiting");
    // A cast vote outranks every later state.
    expect(seatState(make({ votes, abstained: ["p1"] }), "p1")).toBe("voted");
  });
});

describe("real and possible votes", () => {
  it("a cast vote wins over the seats still available", () => {
    const votes = { p1: { outcome: "for", votes: 4, planets: ["mr"] } };
    expect(realVotes(make({ votes, voters: { p1: voter() } }), "p1")).toBe(4);
  });

  it("before the vote, available + extra seats, clamped to the chamber cap", () => {
    const voters = { p1: voter({ available: 6, extra: 2 }) };
    expect(realVotes(make({ voters }), "p1")).toBe(8);
    expect(realVotes(make({ voters: { p1: voter({ available: -4 }) } }), "p1")).toBe(0);
    expect(
      realVotes(make({ voters: { p1: voter({ available: MAX_SEATS_PER_PLAYER + 10 }) } }), "p1"),
    ).toBe(MAX_SEATS_PER_PLAYER);
    expect(realVotes(make(), "missing")).toBe(0);
  });

  it("counts conditional extra seats only with ready votes, unconditional seats always", () => {
    const conditional = { p1: voter({ available: 6, extra: 0, extraIfVoting: 3 }) };
    expect(realVotes(make({ voters: conditional }), "p1")).toBe(9);
    const noReady = { p1: voter({ available: 0, extra: 0, extraIfVoting: 3 }) };
    expect(realVotes(make({ voters: noReady }), "p1")).toBe(0);
    const unconditional = { p1: voter({ available: 0, extra: 3, extraIfVoting: 3 }) };
    expect(realVotes(make({ voters: unconditional }), "p1")).toBe(3);
  });

  it("counts Executive Order trade good votes in the seats a player holds", () => {
    const executive = { p1: voter({ available: 4, total: 6, tradeGoodsVotes: 3 }) };
    expect(realVotes(make({ voters: executive }), "p1")).toBe(7);
    // Without Executive Order the trade-good fields are absent: seats unchanged.
    expect(realVotes(make({ voters: { p1: voter({ available: 4, total: 6 }) } }), "p1")).toBe(4);
    // Conditional extra seats apply when trade goods (or commodities) are the ordinary votes.
    const goodsOnly = {
      p1: voter({
        available: 0,
        tradeGoodsVotes: 2,
        commoditiesVotes: 1,
        extra: 0,
        extraIfVoting: 3,
      }),
    };
    expect(realVotes(make({ voters: goodsOnly }), "p1")).toBe(6);
  });

  it("possible votes come from a ready Predictive Intelligence and stop at the cap", () => {
    const ready = { p1: voter({ predictive: { owned: true, ready: true, votes: 3 } }) };
    expect(possibleVotes(make({ voters: ready }), "p1")).toBe(3);
    expect(
      possibleVotes(make({ voters: { p1: voter({ available: 39, predictive: { owned: true, ready: true, votes: 3 } }) } }), "p1"),
    ).toBe(1);
    expect(possibleVotes(make({ voters: { p1: voter({ predictive: { owned: true, ready: false, votes: 3 } }) } }), "p1")).toBe(0);
    // No ordinary seats means no Predictive Intelligence seats to show (RULES.md 57).
    expect(
      possibleVotes(make({ voters: { p1: voter({ available: 0, predictive: { owned: true, ready: true, votes: 3 } }) } }), "p1"),
    ).toBe(0);
    // Executive Order trade goods and Xander's commodities are ordinary seats for PI.
    const tgOnly = {
      p1: voter({
        available: 0,
        tradeGoodsVotes: 2,
        predictive: { owned: true, ready: true, votes: 3 },
      }),
    };
    expect(possibleVotes(make({ voters: tgOnly }), "p1")).toBe(3);
    const commoditiesOnly = {
      p1: voter({
        available: 0,
        commoditiesVotes: 2,
        predictive: { owned: true, ready: true, votes: 3 },
      }),
    };
    expect(possibleVotes(make({ voters: commoditiesOnly }), "p1")).toBe(3);
    expect(possibleVotes(make({ votes: { p1: { outcome: "for", votes: 1, planets: [] } }, voters: ready }), "p1")).toBe(0);
    expect(possibleVotes(make({ abstained: ["p1"], voters: ready }), "p1")).toBe(0);
    expect(possibleVotes(make({ blocked: ["p1"], voters: ready }), "p1")).toBe(0);
  });
});

describe("the half circle", () => {
  it("seats the table from the bottom left over the card to the bottom right", () => {
    expect(seatPlaces(0)).toEqual([]);
    for (const n of [1, 2, 3, 6, 8]) {
      const places = seatPlaces(n);
      expect(places).toHaveLength(n);
      const left = places.filter((p) => p.side === "left");
      expect(left).toHaveLength(Math.ceil(n / 2));
      expect(left.map((p) => p.up)).toEqual([...left.map((p) => p.up)].sort((x, y) => x - y));
      for (const p of places) {
        expect(p.up).toBeGreaterThan(0);
        expect(p.up).toBeLessThan(1);
        expect(p.inset).toBeGreaterThanOrEqual(0);
        expect(p.inset).toBeLessThan(1);
      }
    }
    // The last voter sits at the floor on the right, opposite the first one.
    const six = seatPlaces(6);
    expect(six[5]).toEqual({ ...six[0], side: "right" });
  });

  it("counts the votes cast and those still to spend", () => {
    const voters = { p1: voter(), p2: voter(), p3: voter() };
    expect(
      chamberVotes(
        make({
          voters,
          voteOrder: ["p2", "p3", "p1"],
          votes: { p2: { outcome: "for", votes: 4, planets: [] } },
          totals: { for: 4, against: 0 },
          abstained: ["p3"],
        }),
      ),
    ).toEqual({ cast: 4, left: 6 });
  });

  it("keeps a short list as it is and puts voted outcomes first in a long one", () => {
    const short = make({ outcomes: ["a", "b"], totals: { b: 3 } });
    expect(outcomesInView(short, null)).toEqual(["a", "b"]);
    const many = Array.from({ length: LONG_LIST + 1 }, (_, i) => `o${i}`);
    const long = make({ outcomes: many, totals: { o9: 3, o4: 5 } });
    expect(outcomesInView(long, "o7").slice(0, 4)).toEqual(["o4", "o9", "o7", "o0"]);
  });
});

describe("the result on the card", () => {
  const label = (o: string) => o.toUpperCase();
  const stamp = (over: Partial<AgendaPhaseData>) =>
    resultStamp(make({ step: "RESOLVED", ...over }), label);

  it("passed, rejected, elected, vetoed, discarded - and nothing before the result", () => {
    expect(resultStamp(make({ step: "COUNTED", pendingOutcome: "for" }), label)).toBeNull();
    expect(stamp({ resolvedOutcome: "for" })).toEqual({ word: "Passed", detail: null, tone: "for" });
    expect(stamp({ resolvedOutcome: "against", decidedBySpeaker: true })).toEqual({
      word: "Rejected",
      detail: "chosen by the speaker",
      tone: "against",
    });
    expect(stamp({ kind: "player", resolvedOutcome: "p1" })).toEqual({
      word: "Elected",
      detail: "P1",
      tone: "elect",
    });
    expect(stamp({ kind: "manual", resolvedOutcome: "x" })?.word).toBe("Resolved");
    const gone = { number: 1, agenda: "x" };
    expect(stamp({ history: [{ ...gone, vetoed: true }] })?.word).toBe("Vetoed");
    expect(stamp({ history: [{ ...gone, voided: true }] })?.word).toBe("Discarded");
  });
});
describe("outcome colours and kinds", () => {
  it("colours For green, Against red and the rest from the palette in order", () => {
    const agenda = make({ outcomes: ["for", "against", "mr", "jord"] });
    expect(outcomeColor(agenda, "for")).toBe("#4ade80");
    expect(outcomeColor(agenda, "against")).toBe("#f87171");
    expect(outcomeColor(agenda, "mr")).not.toBe(outcomeColor(agenda, "jord"));
    // A colour is stable for an outcome, whatever the order of the list.
    expect(outcomeColor(agenda, "mr")).toBe(outcomeColor(make({ outcomes: ["mr"] }), "mr"));
  });

  it("maps every agenda kind to the component behind its outcomes", () => {
    expect(outcomeKind(make({ kind: "planet" }))).toBe("planet");
    expect(outcomeKind(make({ kind: "planet_non_home" }))).toBe("planet");
    expect(outcomeKind(make({ kind: "planet_non_home_not_mecatol" }))).toBe("planet");
    expect(outcomeKind(make({ kind: "law" }))).toBe("agenda");
    expect(outcomeKind(make({ kind: "secret_objective" }))).toBe("objective");
    expect(outcomeKind(make({ kind: "public_objective" }))).toBe("objective");
    expect(outcomeKind(make({ kind: "strategy_card" }))).toBe("strategy");
    expect(outcomeKind(make({ kind: "owned_unit_upgrade" }))).toBe("tech");
    expect(outcomeKind(make({ kind: "for_against" }))).toBeNull();
    expect(outcomeKind(make({ kind: "manual" }))).toBeNull();
  });
});

describe("the current ballot", () => {
  it("Executive Order trade goods, with Xander's commodities on request", () => {
    const v = voter({ tradeGoodsVotes: 3, commoditiesVotes: 2 });
    expect(tradeGoodVoteMax(v, false)).toBe(3);
    expect(tradeGoodVoteMax(v, true)).toBe(5);
    expect(tradeGoodVoteMax(voter(), true)).toBe(0);
  });

  it("sums picked planets, extra, Predictive Intelligence and trade goods", () => {
    const v = voter({ extra: 1, predictive: { owned: true, ready: true, votes: 3 } });
    expect(ballotVotes(v, ["mr"], true, 0)).toBe(10);
    expect(ballotVotes(v, ["mr"], false, 0)).toBe(7);
    expect(ballotVotes(v, ["mr", "jord"], false, 2)).toBe(11);
    // Predictive Intelligence only counts on top of ordinary votes (RULES.md 57).
    expect(ballotVotes(v, [], true, 0)).toBe(1);
    expect(ballotVotes(v, [], true, 2)).toBe(1 + 3 + 2);
    expect(ballotVotes(voter({ singleVote: true, extra: 9 }), ["mr"], true, 4)).toBe(1);
    // A planet that is not the voter's adds nothing (the backend sends only that player's planets).
    expect(ballotVotes(v, ["jord", "unknown"], false, 0)).toBe(1 + 2);
  });

  it("uses conditional extra votes only with an ordinary vote (picked planet or TG)", () => {
    const v = voter({
      extra: 0,
      extraIfVoting: 3,
      predictive: { owned: true, ready: true, votes: 3 },
    });
    expect(ballotVotes(v, [], false, 0)).toBe(0);
    // Predictive Intelligence alone is not an ordinary vote.
    expect(ballotVotes(v, [], true, 0)).toBe(0);
    expect(ballotVotes(v, [], false, 1)).toBe(4);
    expect(ballotVotes(v, ["mr"], false, 0)).toBe(6 + 3);
    // With an ordinary base, PI and the conditional extra both apply.
    expect(ballotVotes(v, ["mr"], true, 0)).toBe(6 + 3 + 3);
    expect(ballotVotes(v, [], true, 1)).toBe(1 + 3 + 3);
    // Unconditional extra votes (PAX Miscount Disclosed) still count on an empty ballot.
    const unconditional = voter({ extra: 3, extraIfVoting: 3 });
    expect(ballotVotes(unconditional, [], false, 0)).toBe(3);
    expect(ballotVotes(unconditional, ["mr"], false, 0)).toBe(6 + 3);
  });

  it("counts the available votes shown under the ballot", () => {
    const v = voter({ extra: 1, predictive: { owned: true, ready: true, votes: 3 } });
    expect(availableBallotVotes(v, 0)).toBe(10);
    expect(availableBallotVotes(v, 4)).toBe(14);
    expect(availableBallotVotes(voter({ predictive: { owned: true, ready: false, votes: 3 } }), 0)).toBe(6);
    // No available influence and no trade goods: no Predictive Intelligence either (RULES.md 57).
    const empty = voter({ available: 0, predictive: { owned: true, ready: true, votes: 3 } });
    expect(availableBallotVotes(empty, 0)).toBe(0);
    expect(availableBallotVotes(empty, 2)).toBe(2 + 3);
    const conditional = voter({
      extra: 0,
      extraIfVoting: 3,
      predictive: { owned: true, ready: true, votes: 3 },
    });
    expect(availableBallotVotes(conditional, 0)).toBe(6 + 3 + 3);
    expect(availableBallotVotes(conditional, 4)).toBe(6 + 3 + 3 + 4);
  });

  it("says why Cast is disabled, and stays silent when it is not", () => {
    const base = { selected: "for", votes: 6, busy: false, required: null };
    expect(castBlockReason(base)).toBeNull();
    expect(castBlockReason({ ...base, busy: true })).toBe("busy");
    expect(castBlockReason({ ...base, selected: null })).toBe("no-outcome");
    expect(castBlockReason({ ...base, selected: "" })).toBe("no-outcome");
    expect(castBlockReason({ ...base, votes: 0 })).toBe("no-votes");
    expect(castBlockReason({ ...base, required: "against" })).toBe("bound-outcome");
    expect(castBlockReason({ ...base, required: "for" })).toBeNull();
    // RULES.md 54.10: no vote lands while the reaction pause is open.
    expect(castBlockReason({ ...base, reactionLabel: "After an agenda is revealed" })).toBe(
      "reaction",
    );
    expect(castBlockReason({ ...base, reactionLabel: null })).toBeNull();
  });
});

describe("the words of the cast button", () => {
  it("reads as one sentence and says why it is disabled", () => {
    expect(castLabel(7, "For")).toBe("Cast 7 votes: For");
    expect(castLabel(1, null)).toBe("Cast 1 vote");
    const ctx = { planetPick: false, requiredLabel: "For" };
    expect(castBlockText(null, ctx)).toBeNull();
    expect(castBlockText("busy", ctx)).toBeNull();
    expect(castBlockText("no-outcome", ctx)).toBe("Choose an outcome first.");
    expect(castBlockText("no-outcome", { ...ctx, planetPick: true })).toBe(
      "Choose a planet on the map first.",
    );
    expect(castBlockText("no-votes", ctx)).toBe("Exhaust at least one planet to vote.");
    expect(castBlockText("bound-outcome", ctx)).toBe("You must vote for For.");
    expect(castBlockText("reaction", ctx)).toBe("The vote opens after the reactions.");
  });
});

describe("the sentence of a step", () => {
  const names = (id: string) => ({ p1: "Sol", p2: "Hacan" })[id] ?? id;

  it("names the actor the table waits for", () => {
    expect(stepActor(make())).toBe("p2");
    expect(stepActor(make({ unresolvable: true }))).toBe("p1");
    expect(stepActor(make({ step: "TIEBREAK" }))).toBe("p1");
    expect(stepActor(make({ step: "COUNTED" }))).toBe("p1");
    expect(stepActor(make({ step: "COMPLETE" }))).toBe("p1");
    expect(stepActor(make({ step: "REVEAL" }))).toBe("p1");
    expect(
      stepActor(
        make({ step: "RESOLVED", riderChoice: { player: "p2", cards: [] } }),
      ),
    ).toBe("p2");
    expect(stepActor(make({ step: "RESOLVED" }))).toBe("p1");
    expect(stepActor(make({ step: "REVEAL", speakerId: null }))).toBeNull();
  });

  it("says what happens now as the actor and as a waiting player", () => {
    const speaking = { actsNow: true, nameOf: names };
    const waiting = { actsNow: false, nameOf: names };
    expect(stepSentence(make({ step: "REVEAL", agendaNumber: 2 }), speaking)).toBe(
      "You reveal agenda 2.",
    );
    expect(stepSentence(make({ step: "REVEAL", agendaNumber: 2 }), waiting)).toBe(
      "Waiting for Sol to reveal agenda 2.",
    );
    expect(stepSentence(make(), speaking)).toBe(
      "You vote: choose an outcome, then the planets to exhaust.",
    );
    expect(stepSentence(make(), waiting)).toBe("Waiting for Hacan to vote.");
    expect(stepSentence(make({ unresolvable: true }), speaking)).toBe(
      "Discard this agenda and reveal another.",
    );
    expect(stepSentence(make({ unresolvable: true }), waiting)).toBe(
      "Waiting for Sol to discard the unresolvable agenda.",
    );
    expect(stepSentence(make({ step: "TIEBREAK" }), speaking)).toBe(
      "No votes were cast. You decide which outcome resolves.",
    );
    expect(stepSentence(make({ step: "TIEBREAK" }), waiting)).toBe(
      "No votes were cast. Waiting for Sol to decide the outcome.",
    );
    expect(stepSentence(make({ step: "COUNTED" }), speaking)).toBe(
      "The votes are counted. Resolve the outcome once nobody reacts.",
    );
    expect(stepSentence(make({ step: "COUNTED" }), waiting)).toBe(
      "Waiting for Sol to resolve the outcome.",
    );
    expect(stepSentence(make({ step: "RESOLVED" }), speaking)).toBe(
      "The outcome is in effect. Continue when everyone has made their choices.",
    );
    expect(stepSentence(make({ step: "RESOLVED" }), waiting)).toBe(
      "Waiting for Sol to continue.",
    );
    const complete = "The agenda phase ends by itself — a new round begins.";
    expect(stepSentence(make({ step: "COMPLETE" }), speaking)).toBe(complete);
    expect(stepSentence(make({ step: "COMPLETE" }), waiting)).toBe(complete);
  });

  it("says the reaction window is open only where the engine blocks the step", () => {
    const reactionLabel = "After an agenda is revealed";
    const speaking = { actsNow: true, nameOf: names, reactionLabel };
    const waiting = { actsNow: false, nameOf: names, reactionLabel };
    expect(reactionBlocksStep(make())).toBe(true);
    expect(
      reactionBlocksStep(
        make({ step: "RESOLVED", riderChoice: { player: "p2", cards: [] } }),
      ),
    ).toBe(true);
    expect(reactionBlocksStep(make({ step: "RESOLVED" }))).toBe(false);
    for (const step of ["REVEAL", "TIEBREAK", "COUNTED", "COMPLETE"] as const) {
      expect(reactionBlocksStep(make({ step }))).toBe(false);
    }
    expect(stepSentence(make(), speaking)).toBe(
      "Reaction window: After an agenda is revealed - the vote starts when it closes.",
    );
    expect(stepSentence(make(), waiting)).toBe(
      "Reaction window: After an agenda is revealed - the vote starts when it closes.",
    );
    expect(
      stepSentence(make({ step: "RESOLVED", riderChoice: { player: "p2", cards: [] } }), speaking),
    ).toBe("Reaction window: After an agenda is revealed - the rider order waits for it to close.");
    // Reveal, tiebreak, confirm and continue are not gated by the pause.
    expect(stepSentence(make({ step: "RESOLVED" }), speaking)).toBe(
      "The outcome is in effect. Continue when everyone has made their choices.",
    );
    expect(stepSentence(make({ step: "COUNTED" }), waiting)).toBe(
      "Waiting for Sol to resolve the outcome.",
    );
    expect(stepSentence(make({ step: "REVEAL" }), waiting)).toBe(
      "Waiting for Sol to reveal agenda 1.",
    );
  });

  it("handles a rider choice and a missing speaker", () => {
    const choice = make({ step: "RESOLVED", riderChoice: { player: "p2", cards: [] } });
    expect(stepSentence(choice, { actsNow: true, nameOf: names })).toBe(
      "Choose the order your riders resolve.",
    );
    expect(stepSentence(choice, { actsNow: false, nameOf: names })).toBe(
      "Waiting for Hacan to order their riders.",
    );
    expect(
      stepSentence(make({ step: "COUNTED", speakerId: null }), { actsNow: false, nameOf: names }),
    ).toBe("Waiting for the speaker to resolve the outcome.");
  });
});
