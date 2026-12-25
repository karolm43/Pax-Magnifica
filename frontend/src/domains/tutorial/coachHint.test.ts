import { describe, expect, it } from "vitest";
import { coachHint, type CoachContext } from "./coachHint";
import { CHAPTERS } from "./tutorialContent";

const base: CoachContext = {
  phase: "action",
  setupPending: false,
  winner: false,
  turnName: "The Federation of Sol",
  myTurn: true,
  myId: "p1",
  turnIsBot: false,
  myCardPicked: true,
  myCardPlayed: false,
  passed: false,
  tookAction: false,
  activeSystem: null,
  tacticalStep: null,
  inCombat: false,
  windowOpen: false,
  myDecision: false,
  isSpeaker: false,
  canAdvancePhase: false,
  cargoShipHeld: false,
  statusStep: null,
  agendaStep: null,
  agendaVoter: false,
  agendaVoted: false,
  agendaPlanetVote: false,
};

const hint = (patch: Partial<CoachContext>) => coachHint({ ...base, ...patch });

describe("coachHint", () => {
  it("strategy phase: pick a card until you have one", () => {
    expect(hint({ phase: "strategy", myCardPicked: false }).title).toBe("Pick a Strategy Card");
    expect(hint({ phase: "strategy", myCardPicked: true }).act).toBe(false);
  });

  it("action phase: lists the actions and blocks Pass before the Strategy Card", () => {
    const h = hint({});
    expect(h.title).toBe("Your turn: take one action");
    expect(h.lines.join(" ")).toContain("only after you have played your Strategy Card");
    expect(hint({ myCardPlayed: true }).lines.join(" ")).toContain("Or Pass");
  });

  it("after an action or a pass: End turn", () => {
    expect(hint({ tookAction: true }).title).toBe("End your turn");
    expect(hint({ passed: true }).lines[0]).toContain("You passed");
  });

  it("tactical action follows the current step", () => {
    expect(hint({ activeSystem: "26", tacticalStep: "MOVEMENT" }).title).toContain("move");
    expect(hint({ activeSystem: "26", tacticalStep: "PRODUCTION" }).chapter).toBe("economy");
    expect(hint({ activeSystem: "26", tacticalStep: "INVASION" }).title).toContain("invasion");
  });

  it("someone else's turn: watch, with the bot named", () => {
    const h = hint({ myTurn: false, turnIsBot: true, turnName: "The Barony of Letnev" });
    expect(h.title).toBe("The Barony of Letnev (bot) is playing");
    expect(h.act).toBe(false);
  });

  it("decision window and combat take priority", () => {
    expect(hint({ myTurn: false, windowOpen: true, myDecision: true }).title).toBe(
      "Your decision",
    );
    expect(hint({ inCombat: true, activeSystem: "26" }).chapter).toBe("combat");
  });

  it("held end-of-turn window: resolve its options instead of pressing End turn (T-0863)", () => {
    const waiting = hint({
      windowOpen: true,
      turnEndWindowOpen: true,
      myDecision: false,
      tookAction: true,
    });
    expect(waiting.title).toBe("End of turn");
    expect(waiting.act).toBe(false);
    expect(waiting.lines.join(" ")).not.toMatch(/press End turn/i);
    const mine = hint({ windowOpen: true, turnEndWindowOpen: true, myDecision: true });
    expect(mine.title).toBe("End of turn");
    expect(mine.act).toBe(true);
    // The turn does not end by itself while an expedition can still be paid for (T-0881).
    expect(mine.lines.join(" ")).toContain("unless an expedition is still possible");
  });

  it("only the expedition left: Finish turn, never End turn (T-0881)", () => {
    const left = hint({ turnEndedEarly: true, tookAction: true });
    expect(left.title).toBe("Finish your turn");
    expect(left.lines.join(" ")).toMatch(/expedition.*press Finish turn/i);
    expect(left.lines.join(" ")).not.toMatch(/End turn/);
    expect(left.act).toBe(true);
  });

  it("everyone is told the phase ends by itself when the game is done", () => {
    const done = hint({ myTurn: false, isSpeaker: true, canAdvancePhase: true });
    expect(done.title).toBe("The phase is ending");
    expect(done.lines.join(" ")).toContain("starts by itself");
  });

  it("status, agenda, setup and the end of the game", () => {
    expect(hint({ phase: "status.scoring" }).chapter).toBe("status");
    expect(hint({ phase: "agenda.voting", myTurn: false }).chapter).toBe("agenda");
    expect(hint({ setupPending: true }).title).toBe("Game setup");
    expect(hint({ winner: true }).title).toBe("The game is over");
  });

  it("status phase: one hint per step and per role, naming the next click", () => {
    const scoring = hint({ phase: "status.scoring", statusStep: "SCORE_OBJECTIVES", myTurn: true });
    expect(scoring.title).toContain("score");
    expect(scoring.lines.join(" ")).toContain("Done scoring");
    expect(scoring.lines.join(" ")).toContain("Score nothing");
    expect(scoring.targetId).toBe("status-objectives");
    expect(scoring.act).toBe(true);

    const waiting = hint({
      phase: "status.scoring",
      statusStep: "SCORE_OBJECTIVES",
      myTurn: false,
      turnName: "The Barony of Letnev",
    });
    expect(waiting.lines.join(" ")).toContain("The Barony of Letnev");
    expect(waiting.act).toBe(false);
    expect(waiting.targetId).toBe("status-panel");

    const reveal = { phase: "status.scoring", statusStep: "REVEAL_OBJECTIVE" };
    expect(hint({ ...reveal, isSpeaker: true })).toMatchObject({ act: true, targetId: "status-reveal" });
    expect(hint({ ...reveal, isSpeaker: false })).toMatchObject({ act: false, targetId: "status-panel" });

    const read = hint({ phase: "status.scoring", statusStep: "READ_OBJECTIVE" });
    expect(read).toMatchObject({ act: true, targetId: "status-continue" });
    expect(read.lines.join(" ")).toContain("Continue");

    const tokens = hint({ phase: "status.scoring", statusStep: "REDISTRIBUTE" });
    expect(tokens.lines.join(" ")).toContain("Confirm");
    expect(tokens.targetId).toBe("status-tokens");

    // T-0276: the phase advances by itself, so the same hint is shown to the table.
    const speaker = hint({
      phase: "status.scoring",
      statusStep: "COMPLETE",
      isSpeaker: true,
      canAdvancePhase: true,
      myTurn: false,
    });
    expect(speaker.title).toBe("The phase is ending");
    expect(speaker.targetId).toBe("phase-panel");
    expect(speaker.lines.join(" ")).toContain("starts by itself");
    const watcher = hint({ phase: "status.scoring", statusStep: "COMPLETE", isSpeaker: false });
    expect(watcher.act).toBe(false);
  });

  it("agenda phase: speaker, voter and waiting get their own hint", () => {
    const reveal = hint({ phase: "agenda.voting", agendaStep: "REVEAL", isSpeaker: true, myTurn: true });
    expect(reveal.title).toContain("reveal");
    expect(reveal.targetId).toBe("agenda-action");
    const read = hint({ phase: "agenda.voting", agendaStep: "REVEAL", myTurn: false, turnName: "X" });
    expect(read.targetId).toBe("agenda-card");

    const voting = hint({ phase: "agenda.voting", agendaStep: "VOTE", agendaVoter: true });
    expect(voting.title).toBe("Your vote");
    expect(voting.lines.join(" ")).toContain("Cast N votes");
    expect(voting.lines.join(" ")).toContain("Abstain");
    // "Elect Planet": the outcome is chosen on the board, and the hint names that button.
    const planet = hint({
      phase: "agenda.voting",
      agendaStep: "VOTE",
      agendaVoter: true,
      agendaPlanetVote: true,
    });
    expect(planet.lines.join(" ")).toContain('"Choose a planet on the map"');
    expect(planet.targetId).toBe("agenda-map-pick");
    const waiting = hint({ phase: "agenda.voting", agendaStep: "VOTE", agendaVoter: false });
    expect(waiting.act).toBe(false);
    expect(waiting.lines.join(" ")).toContain("seats");

    const tie = hint({ phase: "agenda.voting", agendaStep: "TIEBREAK", isSpeaker: true });
    expect(tie.title).toContain("tie");
    expect(tie.targetId).toBe("agenda-outcomes");
    const counted = hint({ phase: "agenda.voting", agendaStep: "COUNTED", isSpeaker: true });
    expect(counted.lines.join(" ")).toContain("Resolve the outcome");
    const resolved = hint({ phase: "agenda.voting", agendaStep: "RESOLVED", isSpeaker: true });
    expect(resolved.lines.join(" ")).toContain("Next agenda");
    expect(resolved.lines.join(" ")).toContain("Ready planets and finish");

    // T-0276: the agenda phase ends by itself - no Council button, no "Next round" in the panel.
    const ended = hint({
      phase: "agenda.voting",
      agendaStep: "COMPLETE",
      isSpeaker: true,
      canAdvancePhase: true,
      myTurn: false,
    });
    expect(ended.title).toBe("The agenda phase is ending");
    expect(ended.lines.join(" ")).toContain("starts by itself");
    // T-0289: the speaker's buttons are gone at COMPLETE, so "Show me" pulses the agenda card.
    expect(ended.targetId).toBe("agenda-card");
    expect(
      hint({ phase: "agenda.voting", agendaStep: null, isSpeaker: true, canAdvancePhase: true, myTurn: false })
        .lines.join(" "),
    ).toContain("starts by itself");
  });

  it("no hint at the end of a phase tells anyone to press a button (T-0289)", () => {
    const ends = [
      hint({ myTurn: false, isSpeaker: true, canAdvancePhase: true }),
      hint({ phase: "agenda.voting", canAdvancePhase: true, isSpeaker: true, myTurn: false }),
      hint({ phase: "status.scoring", statusStep: "COMPLETE", isSpeaker: true }),
      hint({ phase: "status.scoring", statusStep: "COMPLETE", isSpeaker: false }),
      hint({ phase: "agenda.voting", agendaStep: "COMPLETE", isSpeaker: true }),
      hint({ phase: "agenda.voting", agendaStep: "COMPLETE", isSpeaker: false }),
    ];
    for (const h of ends) {
      const text = [h.title, ...h.lines].join(" ");
      expect(text).not.toMatch(/press/i);
      expect(text.toLowerCase()).not.toContain("ends the phase");
      expect(text.toLowerCase()).not.toContain("end agenda phase");
      expect(h.act).toBe(false);
    }
    // The status and agenda "done" hints say the change happens on its own.
    expect(ends[2].lines.join(" ")).toContain("by itself");
    expect(ends[4].lines.join(" ")).toContain("by itself");
  });

  it("game over names the real end reason, not always the VP goal (PT-19)", () => {
    const noObjectives = hint({ winner: true, endReason: "no_objectives" });
    expect(noObjectives.lines.join(" ")).toContain("No public objectives remain");
    expect(noObjectives.lines.join(" ")).not.toContain("victory point goal");

    const roundLimit = hint({ winner: true, endReason: "round_limit", round: 10, maxRounds: 10 });
    expect(roundLimit.lines.join(" ")).toContain("Round 10 has ended");

    const roundLimitNoNumbers = hint({ winner: true, endReason: "round_limit" });
    expect(roundLimitNoNumbers.lines.join(" ")).toContain("round limit was reached");

    const points = hint({ winner: true, endReason: "victory_points", vpsToWin: 10, round: 7 });
    expect(points.lines.join(" ")).toContain("Reached 10 victory points in round 7");

    // No reason carried (older callers): neutral wording, never an invented VP win.
    const unknown = hint({ winner: true, vpsToWin: 10, round: 7 }).lines.join(" ");
    expect(unknown).toContain("The game has ended");
    expect(unknown).not.toContain("victory point goal");
    expect(unknown).not.toContain("Reached 10 victory points");
  });

  it("every hint points at an existing chapter", () => {
    const ids = new Set(CHAPTERS.map((c) => c.id));
    const phases = ["strategy", "action", "status.scoring", "agenda.voting", "unknown"];
    const steps = ["ACTIVATION", "MOVEMENT", "SPACE_CANNON", "SPACE_COMBAT", "INVASION", "PRODUCTION"];
    for (const phase of phases) expect(ids.has(hint({ phase }).chapter)).toBe(true);
    for (const tacticalStep of steps) {
      expect(ids.has(hint({ activeSystem: "1", tacticalStep }).chapter)).toBe(true);
    }
  });

  it("each hint points at the screen region it talks about", () => {
    expect(hint({ phase: "strategy", myCardPicked: false }).targetId).toBe("strategy-cards");
    expect(hint({ activeSystem: "26", tacticalStep: "ACTIVATION" }).targetId).toBe("activate-system");
    expect(hint({ activeSystem: "26", tacticalStep: "MOVEMENT" }).targetId).toBe("tactical-action");
    expect(hint({ activeSystem: "26", tacticalStep: "SPACE_CANNON" }).targetId).toBe("tactical-action");
    expect(hint({ activeSystem: "26", tacticalStep: "INVASION" }).targetId).toBe("tactical-action");
    expect(hint({ activeSystem: "26", tacticalStep: "SPACE_COMBAT" }).targetId).toBe("battle");
    expect(hint({ activeSystem: "26", tacticalStep: "PRODUCTION" }).targetId).toBe("tactical-action");
    expect(hint({ inCombat: true }).targetId).toBe("battle");
    expect(hint({ windowOpen: true, myDecision: true }).targetId).toBe("secondary-decision");
    expect(hint({ myTurn: false, isSpeaker: true, canAdvancePhase: true }).targetId).toBe("phase-panel");
    expect(hint({}).targetId).toBe("turn-controls");
    expect(hint({ tookAction: true }).targetId).toBe("end-turn");
    expect(hint({ myTurn: false }).targetId).toBe("event-log");
    expect(hint({ phase: "status.scoring" }).targetId).toBe("status-panel");
    expect(hint({ phase: "agenda.voting", myTurn: false }).targetId).toBe("agenda-card");
    expect(hint({ setupPending: true }).targetId).toBe("phase-panel");
    expect(hint({ winner: true }).targetId).toBeUndefined();
  });
});
