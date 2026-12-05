/**
 * The live-guide engine (pure). It keeps one guide on screen, ticks its steps off as the
 * player does them and remembers which guides are seen for good.
 *
 * Ticks latch: a step that was done stays ticked, and a later tick also ticks every earlier
 * step (you cannot reach the third without the first). A guide that stops being active
 * before its last visible step is done is not seen - it waits for the next time.
 */
import { GUIDES } from "./index";
import type { Guide, GuideId, GuideStep, GuideWorld } from "./types";

export type GuideProgress = {
  /** The guide on screen now; null when no moment applies. */
  current: GuideId | null;
  /** Steps from the start that are ticked (0..steps.length). */
  ticks: number;
  /** Finished or closed guides, read from and written to `localStorage`. */
  seen: string[];
};

export const EMPTY_PROGRESS: GuideProgress = { current: null, ticks: 0, seen: [] };

/** A step exists now (no `when`, or it says so). */
export function stepVisible(step: GuideStep, world: GuideWorld): boolean {
  return step.when ? step.when(world) !== false : true;
}

/** The player did what the visible step asks. */
export function stepDone(step: GuideStep, world: GuideWorld): boolean {
  return step.done ? step.done(world) === true : false;
}

/** First step at or after `from` that exists now; null = nothing left in this guide. */
export function firstVisibleFrom(
  guide: Guide,
  from: number,
  world: GuideWorld,
): number | null {
  for (let index = from; index < guide.steps.length; index++) {
    if (stepVisible(guide.steps[index], world)) return index;
  }
  return null;
}

/** Highest ticked step + 1, never below `base`. Hidden steps are not judged. */
export function doneThrough(guide: Guide, world: GuideWorld, base = 0): number {
  let through = base;
  guide.steps.forEach((step, index) => {
    if (stepVisible(step, world) && stepDone(step, world)) through = Math.max(through, index + 1);
  });
  return through;
}

const sameSeen = (a: string[], b: string[]) =>
  a.length === b.length && a.every((id, index) => id === b[index]);

function sameProgress(a: GuideProgress, b: GuideProgress): boolean {
  return a.current === b.current && a.ticks === b.ticks && sameSeen(a.seen, b.seen);
}
export { sameProgress };

/** The most urgent active guide that was not seen yet and has something to show. */
export function pendingGuide(
  world: GuideWorld,
  seen: readonly string[],
  guides: readonly Guide[] = GUIDES,
): Guide | null {
  const ordered = [...guides].sort((a, b) => b.priority - a.priority);
  return (
    ordered.find(
      (guide) =>
        !seen.includes(guide.id) &&
        guide.active(world) &&
        firstVisibleFrom(guide, 0, world) !== null,
    ) ?? null
  );
}

/** Whatever moment waits now takes the card; nothing waits => the card is empty. */
function startPending(
  prev: GuideProgress,
  world: GuideWorld,
  guides: readonly Guide[],
): GuideProgress {
  const next = pendingGuide(world, prev.seen, guides);
  if (!next) {
    const cleared: GuideProgress = { current: null, ticks: 0, seen: prev.seen };
    return sameProgress(prev, cleared) ? prev : cleared;
  }
  // Judge the freshly opened guide at once: a step may already be done by the time it shows.
  const ticks = doneThrough(next, world, 0);
  const left = firstVisibleFrom(next, ticks, world);
  if (left === null) {
    return { current: null, ticks: 0, seen: [...prev.seen, next.id] };
  }
  return { current: next.id, ticks, seen: prev.seen };
}

/** One evaluation of the engine: the next progress for this world. */
export function nextProgress(
  prev: GuideProgress,
  world: GuideWorld,
  guides: readonly Guide[] = GUIDES,
): GuideProgress {
  const current =
    prev.current && !prev.seen.includes(prev.current)
      ? guides.find((guide) => guide.id === prev.current)
      : undefined;

  if (current) {
    // A more urgent moment has started (production inside the tactical action, a battle):
    // it takes the card over; the quieter guide is not marked seen and can come back.
    const urgent = pendingGuide(world, prev.seen, guides);
    if (urgent && urgent.id !== current.id && urgent.priority > current.priority) {
      const urgentTicks = doneThrough(urgent, world, 0);
      const urgentLeft = firstVisibleFrom(urgent, urgentTicks, world);
      if (urgentLeft !== null) {
        return { current: urgent.id, ticks: urgentTicks, seen: prev.seen };
      }
    }
    const ticks = doneThrough(current, world, prev.ticks);
    const left = firstVisibleFrom(current, ticks, world);
    if (left === null) {
      // No step exists now. Finished only when every step that is left was really done: a
      // step whose `when` is briefly false (the screen reports it a render later) is not a
      // finish. While the moment still runs, wait for it. Once it is over, the guide is
      // dropped without being seen - it comes back the next time - and a waiting moment
      // takes the card at once, so nothing is left hanging on screen.
      const finished = current.steps.slice(prev.ticks).every((step) => stepDone(step, world));
      if (finished) {
        const seen = prev.seen.includes(current.id) ? prev.seen : [...prev.seen, current.id];
        const next: GuideProgress = { current: null, ticks: 0, seen };
        return sameProgress(prev, next) ? prev : next;
      }
      if (current.active(world)) return prev;
      return startPending({ current: null, ticks: 0, seen: prev.seen }, world, guides);
    }
    if (!current.active(world)) {
      const next: GuideProgress = { current: null, ticks: 0, seen: prev.seen };
      return sameProgress(prev, next) ? prev : next;
    }
    if (ticks === prev.ticks) return prev;
    return { current: current.id, ticks, seen: prev.seen };
  }

  return startPending(prev, world, guides);
}

/** The step the player should do now, with its index. */
export function currentStepOf(
  guide: Guide,
  progress: GuideProgress,
  world: GuideWorld,
): { step: GuideStep; index: number } | null {
  const index = firstVisibleFrom(guide, progress.ticks, world);
  return index === null ? null : { step: guide.steps[index], index };
}

/** The steps to draw in the card: those that exist now, with their tick state. */
export function shownSteps(
  guide: Guide,
  progress: GuideProgress,
  world: GuideWorld,
): { step: GuideStep; index: number; done: boolean; current: boolean }[] {
  const current = firstVisibleFrom(guide, progress.ticks, world);
  return guide.steps.flatMap((step, index) =>
    stepVisible(step, world)
      ? [{ step, index, done: index < progress.ticks, current: index === current }]
      : [],
  );
}
