import { describe, expect, it } from "vitest";
import { MILESTONE_TIPS } from "./milestones";
import { TUTORIAL_TARGETS, type TutorialTargetId } from "./targets";
import {
  TOUR_CHAPTERS,
  nextAvailableStep,
  nextTourChapter,
  resolveStep,
  stepAvailable,
  targetsOf,
  type TourStep,
} from "./tourSteps";
import { TOUR_TASKS } from "./tourTasks";
import { placeCallout, ringBox } from "./TutorialSpotlight";

const el = (name: string) => ({ name }) as unknown as HTMLElement;

function finder(present: TutorialTargetId[]) {
  return (id: TutorialTargetId) => (present.includes(id) ? el(id) : null);
}

const steps: TourStep[] = [
  { id: "a", target: TUTORIAL_TARGETS.map, title: "A", body: "" },
  { id: "b", target: [TUTORIAL_TARGETS.coach, TUTORIAL_TARGETS.phasePanel], title: "B", body: "" },
  { id: "c", target: TUTORIAL_TARGETS.hand, title: "C", body: "" },
  { id: "d", target: TUTORIAL_TARGETS.objectives, title: "D", body: "" },
  { id: "e", target: TUTORIAL_TARGETS.advisor, place: "player", title: "E", body: "" },
];

const allSteps = TOUR_CHAPTERS.flatMap((c) => c.steps);

describe("tour chapters", () => {
  it("are short: 4-7 steps of at most three sentences, with unique ids", () => {
    expect(TOUR_CHAPTERS.map((c) => c.id)).toEqual([
      "board",
      "around",
      "pieces",
      "turn",
      "cards",
      "tabs",
      "story",
      "table",
    ]);
    for (const chapter of TOUR_CHAPTERS) {
      expect(chapter.steps.length).toBeGreaterThanOrEqual(4);
      expect(chapter.steps.length).toBeLessThanOrEqual(7);
      expect(chapter.summary).not.toBe("");
      expect(new Set(chapter.steps.map((s) => s.id)).size).toBe(chapter.steps.length);
    }
    for (const step of allSteps) {
      const sentences = step.body.match(/[.?!](?=\s|$)/g) ?? [];
      expect(sentences.length, step.title).toBeLessThanOrEqual(3);
    }
  });

  it("follow each other to the last one", () => {
    expect(nextTourChapter("board")?.id).toBe("around");
    expect(nextTourChapter("table")).toBeNull();
  });

  it("every task is watched and offered by a step", () => {
    const offered = new Set(allSteps.flatMap((s) => (s.task ? [s.task.id] : [])));
    expect([...offered].sort()).toEqual(Object.keys(TOUR_TASKS).sort());
  });

  it("every target used by a step or a tip is set on a component", () => {
    const sources = Object.entries(
      import.meta.glob<string>("/src/**/*.tsx", { query: "?raw", import: "default", eager: true }),
    )
      .filter(([path]) => !path.endsWith(".test.tsx"))
      .map(([, text]) => text)
      .filter((text) => text.includes("tutorialTarget") || text.includes("FoldTab"))
      .join("\n");
    const keyOf = Object.fromEntries(Object.entries(TUTORIAL_TARGETS).map(([key, id]) => [id, key]));
    const used = new Set([
      ...allSteps.flatMap(targetsOf),
      ...Object.values(MILESTONE_TIPS).map((tip) => tip.targetId),
    ]);
    const unset = [...used].filter(
      (id) => !sources.includes(`TUTORIAL_TARGETS.${keyOf[id]}`) && !sources.includes(`"${id}"`),
    );
    expect(unset).toEqual([]);
  });
});

describe("tour steps", () => {
  it("resolveStep takes the first visible target in fallback order", () => {
    expect(resolveStep(steps[1], finder([TUTORIAL_TARGETS.phasePanel]))).toEqual(el("phase-panel"));
    expect(resolveStep(steps[1], finder([TUTORIAL_TARGETS.phasePanel, TUTORIAL_TARGETS.coach]))).toEqual(
      el("coach"),
    );
    expect(resolveStep(steps[2], finder([]))).toBeNull();
  });

  it("nextAvailableStep skips steps with no target here and trusts steps of another place", () => {
    const find = finder([TUTORIAL_TARGETS.map, TUTORIAL_TARGETS.objectives]);
    const available = (s: TourStep) => stepAvailable(s, "board", find);
    expect(nextAvailableStep(steps, 0, 1, available)).toBe(3);
    expect(nextAvailableStep(steps, 3, -1, available)).toBe(0);
    expect(nextAvailableStep(steps, 3, 1, available)).toBe(4);
    expect(nextAvailableStep(steps, 4, 1, available)).toBeNull();
    expect(nextAvailableStep(steps, 0, -1, available)).toBeNull();
  });
});

describe("spotlight geometry", () => {
  const viewport = { width: 1000, height: 800 };

  it("pads the ring and clips it to the viewport; off-screen = null", () => {
    expect(ringBox({ top: 100, left: 100, width: 50, height: 50 }, viewport)).toEqual({
      top: 94,
      left: 94,
      width: 62,
      height: 62,
    });
    expect(ringBox({ top: 700, left: -100, width: 2000, height: 400 }, viewport)).toEqual({
      top: 694,
      left: 0,
      width: 1000,
      height: 106,
    });
    expect(ringBox({ top: 900, left: 0, width: 100, height: 100 }, viewport)).toBeNull();
  });

  it("places the callout below, above, beside, or inside a full-screen target", () => {
    const size = { width: 300, height: 150 };
    expect(placeCallout({ top: 50, left: 100, width: 100, height: 40 }, size, viewport).side).toBe("below");
    expect(placeCallout({ top: 650, left: 100, width: 100, height: 100 }, size, viewport).side).toBe("above");
    expect(placeCallout({ top: 0, left: 0, width: 200, height: 800 }, size, viewport).side).toBe("right");
    expect(placeCallout({ top: 0, left: 600, width: 400, height: 800 }, size, viewport).side).toBe("left");
    const inside = placeCallout({ top: 0, left: 0, width: 1000, height: 800 }, size, viewport);
    expect(inside.side).toBe("inside");
    expect(inside.top + size.height).toBeLessThanOrEqual(800);
  });

  it("clamps the callout horizontally to the viewport", () => {
    const p = placeCallout({ top: 10, left: 950, width: 40, height: 20 }, { width: 300, height: 100 }, viewport);
    expect(p.left + 300).toBeLessThanOrEqual(1000 - 12);
  });
});
