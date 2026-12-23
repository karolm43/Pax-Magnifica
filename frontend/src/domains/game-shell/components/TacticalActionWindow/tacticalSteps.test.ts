import {
  autoContinue,
  primaryAction,
  lockReason,
  stepPrompt,
  stepStatuses,
  type StepContext,
} from "./tacticalSteps";

const ctx = (over: Partial<StepContext> = {}): StepContext => ({
  system: "Mecatol Rex",
  moved: false,
  stagedShips: 0,
  stagedCargo: 0,
  stagedSystems: 0,
  flightBlocker: null,
  windowType: null,
  inCombat: false,
  combatOwed: false,
  invasionOpen: false,
  invasionEstablish: false,
  invasionResolved: false,
  invasionSimple: false,
  invasionPossible: false,
  reactionPause: false,
  heldPlay: false,
  ownOffer: false,
  noShipsCanReach: false,
  skippingEndsAction: false,
  ...over,
});

describe("step statuses", () => {
  it("steps the window never saw between seen ones were skipped", () => {
    const s = stepStatuses("INVASION", ["MOVEMENT", "INVASION"]);
    expect(s).toEqual({
      MOVEMENT: "done",
      SPACE_CANNON: "skipped",
      SPACE_COMBAT: "skipped",
      INVASION: "active",
      PRODUCTION: "upcoming",
    });
  });

  it("opened mid-action: earlier steps count as done", () => {
    const s = stepStatuses("SPACE_COMBAT", ["SPACE_COMBAT"]);
    expect(s.MOVEMENT).toBe("done");
    expect(s.SPACE_CANNON).toBe("done");
    expect(s.SPACE_COMBAT).toBe("active");
  });
});

describe("primary action", () => {
  it("a staged flight plan flies first", () => {
    const action = primaryAction("MOVEMENT", ctx({ stagedShips: 3, stagedSystems: 2 }));
    expect(action).toEqual({ kind: "fly", label: "Fly 3 ships from 2 systems", disabled: null });
  });

  it("a plan that cannot fly says why", () => {
    const action = primaryAction(
      "MOVEMENT",
      ctx({ stagedShips: 1, stagedSystems: 1, flightBlocker: "Gravity Drive twice" }),
    );
    expect(action.disabled).toBe("Gravity Drive twice");
  });

  it("nothing moved: the next step is explicit about it", () => {
    expect(primaryAction("MOVEMENT", ctx()).label).toBe("Continue without moving");
    expect(primaryAction("MOVEMENT", ctx({ skippingEndsAction: true })).label).toBe(
      "End action without moving",
    );
    expect(primaryAction("MOVEMENT", ctx({ moved: true })).label).toBe("Next step");
  });

  it("skipping movement is gold only when no ship can reach the system", () => {
    expect(primaryAction("MOVEMENT", ctx()).emphasis).toBe("secondary");
    expect(primaryAction("MOVEMENT", ctx({ noShipsCanReach: true })).emphasis).toBeUndefined();
  });

  it("during a combat the window leads back to the battle", () => {
    expect(primaryAction("SPACE_COMBAT", ctx({ inCombat: true })).kind).toBe("battle");
  });

  it("a mandatory combat that did not start yet is started by hand", () => {
    const action = primaryAction("SPACE_COMBAT", ctx({ combatOwed: true }));
    expect(action).toMatchObject({ kind: "startCombat", disabled: null });
  });

  it("the last step finishes the action; open windows lock it with a how-to", () => {
    expect(primaryAction("PRODUCTION", ctx()).kind).toBe("finish");
    const locked = primaryAction("PRODUCTION", ctx({ windowType: "FLEET_POOL" }));
    expect(locked.disabled).toMatch(/fleet pool window/);
  });

  it("an open invasion blocks leaving the step", () => {
    expect(lockReason(ctx({ invasionOpen: true }), "INVASION")).toMatch(/finish or skip/i);
  });

  it("at Establish Control the invasion panel owns the step - the footer button is secondary", () => {
    const action = primaryAction("INVASION", ctx({ invasionEstablish: true }));
    expect(action).toMatchObject({ kind: "next", emphasis: "secondary" });
    // Without an invasion at Establish the footer button is the normal primary "Next step".
    expect(primaryAction("INVASION", ctx()).emphasis).toBeUndefined();
  });
});

describe("auto continue (T-0639)", () => {
  it("movement continues after a successful move batch or when nothing can reach", () => {
    expect(autoContinue("MOVEMENT", ctx({ moved: true }))).toBe(true);
    expect(autoContinue("MOVEMENT", ctx({ noShipsCanReach: true }))).toBe(true);
    // Nothing moved yet and ships can reach: skipping movement is still the player's decision.
    expect(autoContinue("MOVEMENT", ctx())).toBe(false);
    // A staged plan is a decision still to take.
    expect(autoContinue("MOVEMENT", ctx({ moved: true, stagedShips: 2 }))).toBe(false);
  });

  it("space combat continues once the battle ended; other steps do not auto-continue", () => {
    expect(autoContinue("SPACE_COMBAT", ctx())).toBe(true);
    expect(autoContinue("SPACE_COMBAT", ctx({ inCombat: true }))).toBe(false);
    expect(autoContinue("SPACE_COMBAT", ctx({ combatOwed: true }))).toBe(false);
    expect(autoContinue("SPACE_CANNON", ctx())).toBe(false);
    // A resolved non-simple invasion still waits for the manual Next step (director/T-0665 flow);
    // a resolved simple one continues by itself (T-0857 Attempt 2).
    expect(autoContinue("INVASION", ctx({ invasionResolved: true }))).toBe(false);
    expect(
      autoContinue("INVASION", ctx({ invasionResolved: true, invasionSimple: true })),
    ).toBe(true);
    expect(autoContinue("INVASION", ctx({ invasionSimple: true }))).toBe(false);
    expect(autoContinue("PRODUCTION", ctx())).toBe(false);
  });

  it("a reaction pause, held play, own offer or open window holds the flow until it closes", () => {
    expect(autoContinue("MOVEMENT", ctx({ moved: true, reactionPause: true }))).toBe(false);
    expect(autoContinue("MOVEMENT", ctx({ moved: true, heldPlay: true }))).toBe(false);
    expect(autoContinue("MOVEMENT", ctx({ moved: true, ownOffer: true }))).toBe(false);
    expect(autoContinue("MOVEMENT", ctx({ moved: true, windowType: "CAPACITY" }))).toBe(false);
    expect(autoContinue("MOVEMENT", ctx({ moved: true }))).toBe(true);
    expect(autoContinue("SPACE_COMBAT", ctx({ reactionPause: true }))).toBe(false);
  });

  it("an outer wait is phrased as a lock on the footer", () => {
    expect(lockReason(ctx({ reactionPause: true }), "MOVEMENT")).toMatch(/reaction window/);
    expect(lockReason(ctx({ heldPlay: true }), "MOVEMENT")).toMatch(/waiting for reactions/);
    expect(lockReason(ctx({ ownOffer: true }), "MOVEMENT")).toMatch(/open decision/);
  });
});

describe("step prompt", () => {
  it("tells a first-time player where to click", () => {
    expect(stepPrompt("MOVEMENT", ctx())).toMatch(/Click a glowing system/);
    expect(stepPrompt("SPACE_COMBAT", ctx({ combatOwed: true }))).toMatch(/must be fought/);
  });

  it("during a reaction pause, held play or own offer the prompt says to wait (not 'next step')", () => {
    const pause = stepPrompt("MOVEMENT", ctx({ moved: true, reactionPause: true }));
    expect(pause).toMatch(/reaction window/);
    expect(pause).not.toMatch(/Go on to the next step/);
    expect(stepPrompt("MOVEMENT", ctx({ moved: true, heldPlay: true }))).toMatch(
      /waiting for reactions/,
    );
    expect(stepPrompt("MOVEMENT", ctx({ moved: true, ownOffer: true }))).toMatch(/open decision/);
  });

  it("a simple invasion prompt asks to pick a planet and a count, not bombard/skip", () => {
    const prompt = stepPrompt(
      "INVASION",
      ctx({ invasionOpen: true, invasionSimple: true }),
    );
    expect(prompt).toBe("Choose a planet and how many ground forces to land.");
    // Non-simple keeps the bombardment wording.
    expect(stepPrompt("INVASION", ctx({ invasionOpen: true }))).toMatch(/Bombard/);
  });

  it("a resolved simple invasion prompt drops the 'next step' wording", () => {
    expect(
      stepPrompt("INVASION", ctx({ invasionResolved: true, invasionSimple: true })),
    ).toBe("Invasion resolved.");
    expect(stepPrompt("INVASION", ctx({ invasionResolved: true }))).toBe(
      "Invasion resolved. Go on to the next step.",
    );
  });

  it("at Establish Control the prompt matches the invasion body, not 'nothing to land'", () => {
    const prompt = stepPrompt("INVASION", ctx({ invasionEstablish: true }));
    expect(prompt).toMatch(/Control is settled/);
    expect(prompt).toMatch(/exploration cards/);
    expect(prompt).not.toMatch(/Nothing to land/);
  });
});
