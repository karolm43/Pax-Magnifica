import { useLayoutEffect, useState } from "react";
import { moveTowards } from "./tourPlace";
import { TOUR_TASKS } from "./tourTasks";
import { placeOf, resolveStep, type TargetFinder, type TourStep } from "./tourSteps";

/** How often the step's region is looked up: it may fold, move to another tab or mount late. */
const LOOKUP_MS = 120;
/** A tab opened for the first time may still be loading. */
const ARRIVE_MS = 3000;

type View = {
  step: TourStep;
  el: HTMLElement | null;
  /** The region was on screen at least once: from then on the step stays, whatever the player does. */
  found: boolean;
  /** The place is open and the region is not there (another phase, a narrow layout). */
  missing: boolean;
};

/** Takes the screen to the step's place and follows the step's region there. */
export function useTourStep(
  step: TourStep | undefined,
  find: TargetFinder,
  ownFaction: string | undefined,
): Omit<View, "step"> {
  const [view, setView] = useState<View | null>(null);

  useLayoutEffect(() => {
    if (!step) return;
    const startedAt = Date.now();
    let arrived = moveTowards(placeOf(step), ownFaction);
    const atOnce = arrived;
    let found = false;
    const look = () => {
      if (!arrived) arrived = moveTowards(placeOf(step), ownFaction);
      const el = arrived ? resolveStep(step, find) : null;
      found ||= el !== null;
      // Only the seat bar comes after a scroll within the open tab; the rest is there or is not.
      const patient = !atOnce || placeOf(step) === "areas";
      const missing = !found && (!patient || Date.now() - startedAt > ARRIVE_MS);
      setView((prev) =>
        prev?.step === step && prev.el === el && prev.found === found && prev.missing === missing
          ? prev
          : { step, el, found, missing },
      );
    };
    look();
    const timer = window.setInterval(look, LOOKUP_MS);
    return () => window.clearInterval(timer);
  }, [step, find, ownFaction]);

  return view && view.step === step ? view : { el: null, found: false, missing: false };
}

/** Whether the player has done what the step asks, since the step is on screen. */
export function useTourTask(step: TourStep | undefined): boolean {
  const [doneStep, setDoneStep] = useState<TourStep | null>(null);
  useLayoutEffect(() => {
    if (!step?.task) return;
    const stop = TOUR_TASKS[step.task.id](() => setDoneStep(step));
    return () => {
      stop();
      setDoneStep(null);
    };
  }, [step]);
  return step !== undefined && doneStep === step;
}
