import { describe, expect, it } from "vitest";
import { TARGET_SELECTORS, TUTORIAL_TARGETS } from "../targets";
import { nextProgress, currentStepOf } from "./engine";
import { GUIDES } from "./index";
import { GUIDE_EXAMPLES } from "./examples";
import { EMPTY_GUIDE_WORLD, type GuideTarget, type GuideWorld } from "./types";

const allTargets = (): { guide: string; target: GuideTarget }[] =>
  GUIDES.flatMap((guide) =>
    (GUIDE_EXAMPLES[guide.id] ?? []).flatMap((world) =>
      guide.steps.flatMap((step) =>
        step.targets(world).map((target) => ({ guide: guide.id, target })),
      ),
    ),
  );

describe("live guides", () => {
  it("has one guide per moment, 2 to 8 short steps and a unique priority", () => {
    const ids = GUIDES.map((guide) => guide.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(new Set(GUIDES.map((guide) => guide.priority)).size).toBe(GUIDES.length);
    expect([...ids].sort()).toEqual(Object.keys(GUIDE_EXAMPLES).sort());
    for (const guide of GUIDES) {
      expect(guide.title.length, guide.id).toBeGreaterThan(0);
      // Hold is one line: it appears only when the list of earlier steps is not empty.
      expect(guide.steps.length, guide.id).toBeGreaterThanOrEqual(guide.id === "hold" ? 1 : 2);
      // The agenda vote needs three clicks of its own (outcome, planets, cast).
      expect(guide.steps.length, guide.id).toBeLessThanOrEqual(8);
      for (const step of guide.steps) {
        expect(step.text.length, guide.id).toBeGreaterThan(0);
        // One or two short sentences: the guide is read while playing.
        expect((step.text.match(/[.?!](?=\s|$)/g) ?? []).length, step.text).toBeLessThanOrEqual(2);
      }
      expect(guide.active(EMPTY_GUIDE_WORLD), guide.id).toBe(false);
    }
  });

  it("every guide runs from its first world to a seen guide", () => {
    for (const guide of GUIDES) {
      const worlds = GUIDE_EXAMPLES[guide.id];
      let progress = nextProgress({ current: null, ticks: 0, seen: [] }, worlds[0], [guide]);
      expect(progress.current, guide.id).toBe(guide.id);
      for (const world of worlds.slice(1)) progress = nextProgress(progress, world, [guide]);
      expect(progress.seen, guide.id).toContain(guide.id);
      expect(progress.current, guide.id).toBeNull();
    }
  });

  it("no step is ticked together with the one before it", () => {
    for (const guide of GUIDES) {
      const [first] = GUIDE_EXAMPLES[guide.id];
      expect(nextProgress({ current: null, ticks: 0, seen: [] }, first, [guide]).ticks, guide.id).toBe(0);
    }
    for (const id of ["strategy-pick", "secondary", "board-choice", "combat", "production"]) {
      const guide = GUIDES.find((g) => g.id === id)!;
      const [first, second] = GUIDE_EXAMPLES[guide.id];
      const open = nextProgress({ current: null, ticks: 0, seen: [] }, first, [guide]);
      expect(nextProgress(open, second, [guide]), id).toMatchObject({ current: id, ticks: 1 });
    }
  });

  it("keeps production open on its last step after the build", () => {
    const guide = GUIDES.find((g) => g.id === "production")!;
    const [empty, cart, built] = GUIDE_EXAMPLES.production;
    let progress = nextProgress({ current: null, ticks: 0, seen: [] }, empty, [guide]);
    expect(progress).toMatchObject({ current: "production", ticks: 0 });
    progress = nextProgress(progress, cart, [guide]);
    expect(progress).toMatchObject({ current: "production", ticks: 1 });
    progress = nextProgress(progress, built, [guide]);
    expect(progress).toMatchObject({ current: "production", ticks: 2 });
    expect(progress.seen).not.toContain("production");
  });

  it("exploration: a card drawn when the planet was taken starts at the choice, not a ticked draw step", () => {
    const guide = GUIDES.find((g) => g.id === "exploration")!;
    const drawn = GUIDE_EXAMPLES.exploration[1];
    const progress = nextProgress({ current: null, ticks: 0, seen: [] }, drawn, [guide]);
    expect(progress).toMatchObject({ current: "exploration", ticks: 0 });
    expect(currentStepOf(guide, progress, drawn)?.index).toBe(1);
  });

  it("exploration: ends when nothing waits, with no Done step", () => {
    const guide = GUIDES.find((g) => g.id === "exploration")!;
    expect(guide.steps).toHaveLength(2);
    expect(guide.steps.some((step) => /done/i.test(`${step.text} ${step.short ?? ""}`))).toBe(false);
    const [start, choice] = GUIDE_EXAMPLES.exploration;
    let progress = nextProgress({ current: null, ticks: 0, seen: [] }, start, [guide]);
    progress = nextProgress(progress, choice, [guide]);
    expect(currentStepOf(guide, progress, choice)?.index).toBe(1);
    const onlyDoneLeft = {
      ...EMPTY_GUIDE_WORLD,
      phase: "action",
      setupPending: false,
      myTurn: true,
      myCardPicked: true,
      exploring: false,
    };
    progress = nextProgress(progress, onlyDoneLeft, [guide]);
    expect(progress).toMatchObject({ current: null, seen: ["exploration"] });
  });

  it("combat: the last step waits while the round opens and returns for the roll", () => {
    const guide = GUIDES.find((g) => g.id === "combat")!;
    const [start, assign] = GUIDE_EXAMPLES.combat;
    const base = { ...EMPTY_GUIDE_WORLD, phase: "action", setupPending: false, myTurn: true, myCardPicked: true };
    let progress = nextProgress({ current: null, ticks: 0, seen: [] }, start, [guide]);
    progress = nextProgress(progress, assign, [guide]);
    const announce = { ...base, inCombat: true, combatRound: 1 };
    progress = nextProgress(progress, announce, [guide]);
    expect(currentStepOf(guide, progress, announce)).toBeNull();
    const roll = { ...base, inCombat: true, combatRound: 2, screen: ["battle-roll" as const] };
    progress = nextProgress(progress, roll, [guide]);
    expect(currentStepOf(guide, progress, roll)?.index).toBe(2);
  });

  it("passing: only once the tactic pool is empty", () => {
    const passing = GUIDES.find((g) => g.id === "passing")!;
    const base = { ...EMPTY_GUIDE_WORLD, phase: "action", setupPending: false, myTurn: true, myCardPicked: true, myCardPlayed: true };
    expect(passing.active({ ...base, passed: true, tacticTokens: 3 })).toBe(false);
    expect(passing.active({ ...base, passed: true, tacticTokens: 0 })).toBe(true);
    // After an action, only the confirmation dialog (or passing) makes the guide appear.
    const afterAction = { ...base, tookAction: true, passed: false, tacticTokens: 0 };
    expect(passing.active({ ...afterAction, screen: [] })).toBe(false);
    expect(passing.active({ ...afterAction, screen: ["pass-confirm"] })).toBe(true);
  });

  it("a more urgent moment takes the card over (production inside the tactical action)", () => {
    const tactical = GUIDES.find((g) => g.id === "tactical-activation")!;
    const production = GUIDES.find((g) => g.id === "production")!;
    const base = { ...EMPTY_GUIDE_WORLD, phase: "action", setupPending: false, myTurn: true, myCardPicked: true };
    const [start, activation] = GUIDE_EXAMPLES["tactical-activation"];
    let progress = nextProgress({ current: null, ticks: 0, seen: [] }, start, [tactical, production]);
    expect(progress.current).toBe("tactical-activation");
    progress = nextProgress(progress, activation, [tactical, production]);
    const producing = { ...base, activeSystem: "26", tacticalStep: "PRODUCTION", moved: true };
    progress = nextProgress(progress, producing, [tactical, production]);
    expect(progress.current).toBe("production");
    expect(progress.seen).not.toContain("tactical-activation");
  });

  it("an unfinished guide whose moment is over is dropped unseen, and a waiting moment starts", () => {
    const production = GUIDES.find((g) => g.id === "production")!;
    const before = {
      ...EMPTY_GUIDE_WORLD,
      phase: "action",
      setupPending: false,
      myTurn: true,
      myCardPicked: true,
      tacticalStep: "PRODUCTION",
      productionCart: 3,
    };
    let progress = nextProgress({ current: null, ticks: 0, seen: [] }, before);
    expect(progress).toMatchObject({ current: "production", ticks: 1 });

    // End turn after emptying the cart by hand: nothing was built, so the guide was not done.
    const ended = { ...before, myTurn: false, tookAction: true, tacticalStep: null, productionCart: 0 };
    progress = nextProgress(progress, ended);
    expect(progress.current).toBeNull();
    expect(progress.seen).not.toContain("production");

    // The next moment that waits for the player takes the card at once, not on a later render.
    const choice = {
      ...ended,
      pick: { systems: ["26"], planets: [], selected: false },
    };
    const taken = nextProgress(
      { current: "production", ticks: 1, seen: [] },
      choice,
    );
    expect(taken).toMatchObject({ current: "board-choice", ticks: 0 });
    expect(taken.seen).not.toContain("production");
    expect(production.active(choice)).toBe(false);
  });

  it("status and agenda guides follow every step and finish at the end of the phase", () => {
    const statusGuide = GUIDES.find((g) => g.id === "status")!;
    const statusWorld = (patch: Partial<GuideWorld>): GuideWorld => ({
      ...EMPTY_GUIDE_WORLD,
      phase: "status.scoring",
      setupPending: false,
      ...patch,
    });
    const scoring = statusWorld({ statusStep: "SCORE_OBJECTIVES", myTurn: true, statusScoreable: true });
    let progress = nextProgress({ current: null, ticks: 0, seen: [] }, scoring, [statusGuide]);
    expect(currentStepOf(statusGuide, progress, scoring)?.step.short).toBe("Score, or Score nothing");
    // Nothing to score: the same step points at the button that ends it.
    const nothing = statusWorld({ statusStep: "SCORE_OBJECTIVES", myTurn: true });
    expect(currentStepOf(statusGuide, progress, nothing)?.step.targets(nothing)).toEqual([
      { kind: "region", id: "status-finish" },
    ]);
    expect(currentStepOf(statusGuide, progress, scoring)?.step.targets(scoring)).toEqual([
      { kind: "region", id: "status-score" },
    ]);
    const waiting = statusWorld({ statusStep: "SCORE_OBJECTIVES", myTurn: false });
    expect(currentStepOf(statusGuide, progress, waiting)?.step.short).toBe("Wait for your turn");
    const others = statusWorld({ statusStep: "SCORE_OBJECTIVES", myTurn: false, statusScored: true });
    expect(currentStepOf(statusGuide, progress, others)?.step.short).toBe("Others still scoring");
    const speaker = statusWorld({ statusStep: "REVEAL_OBJECTIVE", myTurn: true });
    expect(currentStepOf(statusGuide, progress, speaker)?.step.targets(speaker)).toEqual([
      { kind: "region", id: "status-reveal" },
    ]);
    const table = statusWorld({ statusStep: "REVEAL_OBJECTIVE", myTurn: false });
    expect(currentStepOf(statusGuide, progress, table)?.step.short).toBe("Speaker reveals");
    const read = statusWorld({ statusStep: "READ_OBJECTIVE" });
    expect(currentStepOf(statusGuide, progress, read)?.step.targets(read)).toEqual([
      { kind: "region", id: "status-continue" },
    ]);
    const tokens = statusWorld({ statusStep: "REDISTRIBUTE" });
    expect(currentStepOf(statusGuide, progress, tokens)?.step.short).toBe("Split tokens, Confirm");
    progress = nextProgress(progress, statusWorld({ statusStep: "COMPLETE" }), [statusGuide]);
    const complete = statusWorld({ statusStep: "COMPLETE" });
    expect(currentStepOf(statusGuide, progress, complete)?.step.short).toBe("Phase ends by itself");

    const agendaGuide = GUIDES.find((g) => g.id === "agenda")!;
    const agendaWorld = (patch: Partial<GuideWorld>): GuideWorld => ({
      ...EMPTY_GUIDE_WORLD,
      phase: "agenda.voting",
      setupPending: false,
      ...patch,
    });
    const open = agendaWorld({ agendaStep: "REVEAL" });
    progress = nextProgress({ current: null, ticks: 0, seen: [] }, open, [agendaGuide]);
    expect(currentStepOf(agendaGuide, progress, open)?.step.short).toBe("Reveal the agenda");
    const outcome = agendaWorld({ agendaStep: "VOTE", agendaVoter: true, agendaVotePlanets: 2 });
    progress = nextProgress(progress, outcome, [agendaGuide]);
    expect(currentStepOf(agendaGuide, progress, outcome)?.step.short).toBe("Choose the outcome");
    const planets = agendaWorld({ agendaStep: "VOTE", agendaVoter: true, agendaVotePlanets: 2, agendaOutcomeChosen: true });
    progress = nextProgress(progress, planets, [agendaGuide]);
    expect(currentStepOf(agendaGuide, progress, planets)?.step.short).toBe("Pick the planets");
    const cast = agendaWorld({ agendaStep: "VOTE", agendaVoter: true, agendaVotePlanets: 2, agendaOutcomeChosen: true, agendaPlanetsPicked: 2 });
    progress = nextProgress(progress, cast, [agendaGuide]);
    expect(currentStepOf(agendaGuide, progress, cast)?.step.short).toBe("Cast your votes");
    const theirs = agendaWorld({ agendaStep: "VOTE", agendaVoter: false });
    expect(currentStepOf(agendaGuide, progress, theirs)?.step.short).toBe("Wait for the vote");
    const tie = agendaWorld({ agendaStep: "TIEBREAK" });
    expect(currentStepOf(agendaGuide, progress, tie)?.step.short).toBe("The speaker decides");
    const counted = agendaWorld({ agendaStep: "COUNTED" });
    expect(currentStepOf(agendaGuide, progress, counted)?.step.short).toBe("Resolve the outcome");
    const result = agendaWorld({ agendaStep: "RESOLVED" });
    expect(currentStepOf(agendaGuide, progress, result)?.step.short).toBe("The result");
    const end = agendaWorld({ agendaStep: null });
    expect(agendaGuide.active(end)).toBe(false);
  });

  it("a window that asks the viewer goes before the status and the agenda phase", () => {
    const inAgenda = {
      ...EMPTY_GUIDE_WORLD,
      phase: "agenda.voting",
      setupPending: false,
      agendaStep: "VOTE" as const,
      agendaVoter: true,
      agendaVotePlanets: 1,
      transactionPartner: "p2",
    };
    expect(nextProgress({ current: null, ticks: 0, seen: [] }, inAgenda).current).toBe("transaction");
    const inStatus = {
      ...EMPTY_GUIDE_WORLD,
      phase: "status.scoring",
      setupPending: false,
      statusStep: "SCORE_OBJECTIVES" as const,
      myTurn: true,
      statusScoreable: true,
      reactionWindow: true,
    };
    expect(nextProgress({ current: null, ticks: 0, seen: [] }, inStatus).current).toBe("reactions");
  });

  it("no guide stays on screen once its moment is over, from any of its tick positions", () => {
    // An idle screen: no phase moment, no window, no battle, nobody's turn.
    const idle = { ...EMPTY_GUIDE_WORLD, phase: "action", setupPending: false };
    for (const guide of GUIDES) {
      for (let ticks = 0; ticks <= guide.steps.length; ticks++) {
        const progress = nextProgress({ current: guide.id, ticks, seen: [] }, idle, [guide]);
        expect(progress.current, `${guide.id} at tick ${ticks}`).toBeNull();
      }
    }
  });

  it("every step the player sees points at something", () => {
    for (const guide of GUIDES) {
      for (const world of GUIDE_EXAMPLES[guide.id]) {
        if (!guide.active(world)) continue;
        const progress = nextProgress({ current: null, ticks: 0, seen: [] }, world, [guide]);
        const current = currentStepOf(guide, progress, world);
        if (!current) continue;
        expect(
          current.step.targets(world).length,
          `${guide.id} step ${current.index}: ${current.step.text}`,
        ).toBeGreaterThan(0);
      }
    }
  });

  it("every step has a short line for the folded callout", () => {
    for (const guide of GUIDES) {
      for (const step of guide.steps) {
        expect(step.short, `${guide.id}: ${step.text}`).toBeTruthy();
        // The folded line must still name the click, so it carries a few words.
        expect(step.short!.length, `${guide.id}: ${step.short}`).toBeLessThanOrEqual(30);
      }
    }
  });

  it("only points at known regions and at systems / planets with an id", () => {
    const regions = new Set<string>(Object.values(TUTORIAL_TARGETS));
    for (const { guide, target } of allTargets()) {
      if (target.kind === "region") expect(regions.has(target.id), guide).toBe(true);
      else expect(target.id.length, guide).toBeGreaterThan(0);
    }
  });

  it("every region target is set on a component", () => {
    const sources = Object.entries(
      import.meta.glob<string>("/src/**/*.tsx", { query: "?raw", import: "default", eager: true }),
    )
      .filter(([path]) => !path.endsWith(".test.tsx"))
      .map(([, text]) => text)
      .filter((text) => text.includes("tutorialTarget") || text.includes("FoldTab"))
      .join("\n");
    const keyOf = Object.fromEntries(
      Object.entries(TUTORIAL_TARGETS).map(([key, id]) => [id, key]),
    ) as Record<string, string>;
    const used = new Set(
      allTargets()
        .filter(({ target }) => target.kind === "region")
        .map(({ target }) => (target.kind === "region" ? target.id : "")),
    );
    const unset = [...used].filter(
      (id) => !(id in TARGET_SELECTORS) && !sources.includes(`TUTORIAL_TARGETS.${keyOf[id]}`) && !sources.includes(`"${id}"`),
    );
    expect(unset).toEqual([]);
  });
});
