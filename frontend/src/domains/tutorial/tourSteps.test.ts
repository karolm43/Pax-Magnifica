import { describe, expect, it } from "vitest";
import { GUIDES } from "./guides";
import { GUIDE_EXAMPLES } from "./guides/examples";
import { TARGET_SELECTORS, TUTORIAL_TARGETS, type TutorialTargetId } from "./targets";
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
      "status",
      "agenda",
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
    expect(nextTourChapter("table")?.id).toBe("status");
    expect(nextTourChapter("agenda")).toBeNull();
  });

  it("every task is watched and offered by a step", () => {
    const offered = new Set(allSteps.flatMap((s) => (s.task ? [s.task.id] : [])));
    expect([...offered].sort()).toEqual(Object.keys(TOUR_TASKS).sort());
  });

  it("every Try it step points at something concrete, not only at the whole board", () => {
    for (const step of allSteps) {
      if (!step.task) continue;
      expect(targetsOf(step)[0], step.title).not.toBe(TUTORIAL_TARGETS.map);
    }
  });

  it("board steps about a system point at the viewer's home system first", () => {
    const systems = TOUR_CHAPTERS.find((c) => c.id === "board")!.steps.find((s) => s.id === "systems")!;
    expect(targetsOf(systems)[0]).toBe(TUTORIAL_TARGETS.ownSystem);
    const stories = TOUR_CHAPTERS.find((c) => c.id === "story")!.steps.find((s) => s.id === "lore-cards")!;
    expect(targetsOf(stories)[0]).toBe(TUTORIAL_TARGETS.ownSystem);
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
      ...GUIDES.flatMap((guide) =>
        (GUIDE_EXAMPLES[guide.id] ?? []).flatMap((world) =>
          guide.steps.flatMap((step) =>
            step.targets(world).flatMap((target) => (target.kind === "region" ? [target.id] : [])),
          ),
        ),
      ),
    ]);
    const unset = [...used].filter(
      (id) => !(id in TARGET_SELECTORS) && !sources.includes(`TUTORIAL_TARGETS.${keyOf[id]}`) && !sources.includes(`"${id}"`),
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
