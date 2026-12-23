/**
 * The current live guide for the card: engine state in memory, seen guides in the store
 * (the same `tutorial:tips-seen` key the milestone tips used, so old visits still count).
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { useTutorialStore } from "../tutorialStore";
import {
  currentStepOf,
  nextProgress,
  sameProgress,
  shownSteps,
  type GuideProgress,
} from "./engine";
import { GUIDES } from "./index";
import type { Guide, GuideId, GuideStep, GuideWorld } from "./types";

export type LiveGuide = {
  guide: Guide;
  step: GuideStep;
  index: number;
  /** Every step that exists now, with its tick state (for the card list). */
  shown: ReturnType<typeof shownSteps>;
};

const NONE: Guide[] = [];
const NOT_SEEN: string[] = [];

/**
 * `enabled`: nothing else of the tutorial is on screen. Tips turned off: only what was asked for.
 * `onMap` false: another page is open; a guide of the map waits at its step until the map is back.
 */
export function useLiveGuide(world: GuideWorld, enabled: boolean, onMap = true): LiveGuide | null {
  const seenTips = useTutorialStore((state) => state.seenTips);
  const tipsDisabled = useTutorialStore((state) => state.tipsDisabled);
  const asked = useTutorialStore((state) => state.asked?.id ?? null);
  const clearAsked = useTutorialStore((state) => state.clearAsked);
  const guides = useMemo(() => {
    const wanted = asked ? GUIDES.filter((guide) => guide.id === asked) : tipsDisabled ? NONE : GUIDES;
    return onMap ? wanted : wanted.filter((guide) => guide.anyPage);
  }, [asked, tipsDisabled, onMap]);
  // What was asked for shows even if it was seen.
  const known = asked ? NOT_SEEN : seenTips;
  const markTipSeen = useTutorialStore((state) => state.markTipSeen);
  const [progress, setProgress] = useState<GuideProgress>(() => ({
    current: null,
    ticks: 0,
    seen: seenTips,
  }));

  useEffect(() => {
    setProgress((prev) => {
      const sameSeen =
        prev.seen.length === known.length && prev.seen.every((id, i) => id === known[i]);
      const base = sameSeen ? prev : { ...prev, seen: known };
      // Hidden (a tour/offer is drawn): the progress waits, it is not forgotten.
      const waits = !onMap && base.current !== null && !guides.some((guide) => guide.id === base.current);
      const next = enabled && !waits ? nextProgress(base, world, guides) : base;
      return sameProgress(prev, next) ? prev : next;
    });
  });

  useEffect(() => {
    for (const id of progress.seen) {
      if (!seenTips.includes(id)) markTipSeen(id as GuideId);
    }
  }, [progress.seen, seenTips, markTipSeen]);

  // What was asked for is over: done, or its moment has passed.
  const opened = useRef<GuideId | null>(null);
  if (asked === null) opened.current = null;
  else if (progress.current === asked) opened.current = asked;
  const over =
    asked !== null &&
    (!enabled ||
      // "Seen" from an earlier time does not count: it has to have been on screen since.
      (opened.current === asked && progress.seen.includes(asked)) ||
      (progress.current === null && !guides.some((guide) => guide.active(world))));
  useEffect(() => {
    if (over) clearAsked();
  }, [over, clearAsked]);

  if (!enabled) return null;
  const guide = guides.find((candidate) => candidate.id === progress.current);
  if (!guide) return null;
  const current = currentStepOf(guide, progress, world);
  if (!current) return null;
  return {
    guide,
    step: current.step,
    index: current.index,
    shown: shownSteps(guide, progress, world),
  };
}
