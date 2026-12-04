import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { IconArrowLeft, IconArrowRight, IconCircle, IconCircleCheck, IconRoute } from "@tabler/icons-react";
import { Button, CloseButton, ESCAPE_PRIORITY, useEscapeLayer } from "@/ds";
import { DEFAULT_GAME_ID } from "@/config";
import { useCleanViewStore } from "@/domains/navigation/cleanView";
import { useViewerSeat } from "@/hooks/useViewerSeat";
import { TUTORIAL_TARGETS, findTutorialTarget } from "./targets";
import { TutorialSpotlight } from "./TutorialSpotlight";
import { currentPlace, rememberPlace } from "./tourPlace";
import {
  TOUR_CHAPTERS,
  nextAvailableStep,
  stepAvailable,
  targetsOf,
  type TargetFinder,
  type TourChapter,
  type TourStep,
} from "./tourSteps";
import { useTourStep, useTourTask } from "./useTourStep";
import { useTutorialStore } from "./tutorialStore";
import styles from "./TutorialTour.module.css";

/** The offer waits for the HUD to mount (and the intro to settle) before it shows. */
const OFFER_DELAY_MS = 1500;
/** How long a "Show me" pulse ring stays on its target. */
const PULSE_MS = 2500;
/** Windows the tour cannot explain from above: the offer waits until they are gone. */
const COVERED = "[data-fullscreen-overlay], .ds-modal-backdrop[data-open]";
/** Open popups and windows: Esc and the arrows are theirs. */
const OPEN_POPUP = '[role="dialog"][data-open], [role="alertdialog"][data-open]';

const defaultFind: TargetFinder = (id) => findTutorialTarget(id);

const isTyping = (target: EventTarget | null) =>
  target instanceof Element &&
  target.closest("input, textarea, select, [contenteditable='true']") !== null;

/** "Show me" / milestone pointer: pulse on `pulseTarget`, cleared after a moment or on any click. */
function PulseRing() {
  const pulseTarget = useTutorialStore((s) => s.pulseTarget);
  const clearPulse = useTutorialStore((s) => s.clearPulse);

  useEffect(() => {
    if (!pulseTarget) return;
    const timer = window.setTimeout(clearPulse, PULSE_MS);
    // Deferred, so the click that started the pulse ("Show me") does not clear it at once.
    const listen = window.setTimeout(() => window.addEventListener("pointerdown", clearPulse, true), 0);
    return () => {
      window.clearTimeout(timer);
      window.clearTimeout(listen);
      window.removeEventListener("pointerdown", clearPulse, true);
    };
  }, [pulseTarget, clearPulse]);

  if (!pulseTarget) return null;
  return <TutorialSpotlight target={pulseTarget} variant="pulse" />;
}

function TourOffer({ gameId }: { gameId: string }) {
  const startTour = useTutorialStore((s) => s.startTour);
  const endTour = useTutorialStore((s) => s.endTour);
  const skipAll = useTutorialStore((s) => s.skipAll);
  const openGuide = useTutorialStore((s) => s.openGuide);
  const resumed = useTutorialStore((s) => s.tourDone.length > 0);

  return (
    <div className={styles.offer} role="dialog" aria-label="Screen tour">
      <IconRoute size={18} className={styles.offerIcon} aria-hidden="true" />
      <p className={styles.offerText}>
        {resumed ? "Go on with the tour of the screen?" : "Take a tour of the screen, in short chapters?"}
      </p>
      <div className={styles.offerActions}>
        <Button variant="subtle" size="xs" onClick={() => skipAll(gameId)}>
          Skip all
        </Button>
        <Button variant="default" size="xs" onClick={() => endTour(gameId)}>
          Not now
        </Button>
        <Button
          variant="default"
          size="xs"
          onClick={() => {
            endTour(gameId);
            openGuide("tour");
          }}
        >
          Choose a chapter
        </Button>
        <Button size="xs" onClick={() => startTour()}>
          Start tour
        </Button>
      </div>
    </div>
  );
}

function TourCallout({
  chapter,
  step,
  position,
  total,
  taskDone,
  hasBack,
  nextChapter,
  last,
  onBack,
  onNext,
  onClose,
  onSkipAll,
}: {
  chapter: TourChapter;
  step: TourStep;
  position: number;
  total: number;
  taskDone: boolean;
  hasBack: boolean;
  /** Title of the chapter that follows; null after the last one. */
  nextChapter: string | null;
  /** The last step of the chapter. */
  last: boolean;
  onBack: () => void;
  onNext: () => void;
  onClose: () => void;
  onSkipAll: () => void;
}) {
  const TaskIcon = taskDone ? IconCircleCheck : IconCircle;
  return (
    <>
      <header className={styles.head}>
        <span className={styles.chapter}>{chapter.title}</span>
        <span className={styles.counter} aria-label={`Step ${position} of ${total}`}>
          {position} / {total}
        </span>
        <CloseButton size="sm" aria-label="Close tour" onClick={onClose} />
      </header>
      <h3 className={styles.title}>{step.title}</h3>
      <p className={styles.body}>{step.body}</p>
      {step.task && (
        <p className={styles.task} role="status" data-done={taskDone || undefined}>
          <TaskIcon size={16} aria-hidden="true" />
          <span>
            {taskDone ? "Done: " : "Try it: "}
            {step.task.label}
          </span>
        </p>
      )}
      <footer className={styles.actions}>
        {last && nextChapter ? (
          <Button variant="subtle" size="xs" onClick={onClose}>
            Stop here
          </Button>
        ) : (
          <Button variant="subtle" size="xs" onClick={onSkipAll}>
            Skip all
          </Button>
        )}
        <span className={styles.spacer} />
        <Button
          variant="default"
          size="xs"
          disabled={!hasBack}
          leftSection={<IconArrowLeft size={14} aria-hidden="true" />}
          onClick={onBack}
        >
          Back
        </Button>
        {last && !nextChapter ? (
          <Button size="xs" onClick={onNext}>
            Finish
          </Button>
        ) : (
          <Button size="xs" rightSection={<IconArrowRight size={14} aria-hidden="true" />} onClick={onNext}>
            {last ? `Next: ${nextChapter}` : "Next"}
          </Button>
        )}
      </footer>
    </>
  );
}

/**
 * Screen tour (Layer 2): the first-visit offer, the spotlighted steps of a chapter (Back / Next,
 * arrow keys, Escape) and the "Show me" pulse ring. A step takes the screen to its tab or to the
 * player areas; afterwards the player is back where they were. Steps whose regions are not on
 * screen (another phase, a narrow layout) are skipped. All state in `useTutorialStore`.
 */
export function TutorialTour({
  chapters = TOUR_CHAPTERS,
  find = defaultFind,
  offerDelayMs = OFFER_DELAY_MS,
}: {
  chapters?: TourChapter[];
  find?: TargetFinder;
  offerDelayMs?: number;
} = {}) {
  const params = useParams<{ mapid: string }>();
  const gameId = params.mapid ?? DEFAULT_GAME_ID;
  const ownFaction = useViewerSeat()?.faction;
  const tour = useTutorialStore((s) => s.tour);
  const tourOffered = useTutorialStore((s) => s.tourOffered);
  const offerTourIfFirstVisit = useTutorialStore((s) => s.offerTourIfFirstVisit);
  const startTour = useTutorialStore((s) => s.startTour);
  const setTourStep = useTutorialStore((s) => s.setTourStep);
  const markChapterDone = useTutorialStore((s) => s.markChapterDone);
  const endTour = useTutorialStore((s) => s.endTour);
  const skipAll = useTutorialStore((s) => s.skipAll);
  const setTourReady = useTutorialStore((s) => s.setTourReady);
  /** Direction of the last move, so that a missing region is skipped the same way. */
  const [dir, setDir] = useState<1 | -1>(1);
  /** Steps whose region was not there when the tour arrived. */
  const [missing, setMissing] = useState<ReadonlySet<TourStep>>(new Set());

  useEffect(() => {
    setTourReady(true);
    return () => setTourReady(false);
  }, [setTourReady]);

  useEffect(() => {
    let timer: number | undefined;
    const offer = () => {
      if (document.querySelector(COVERED)) timer = window.setTimeout(offer, OFFER_DELAY_MS);
      else offerTourIfFirstVisit(gameId);
    };
    if (offerDelayMs <= 0) offer();
    else timer = window.setTimeout(offer, offerDelayMs);
    return () => window.clearTimeout(timer);
  }, [gameId, offerDelayMs, offerTourIfFirstVisit]);

  const running = tour !== null;
  const chapterIndex = tour ? chapters.findIndex((c) => c.id === tour.chapter) : -1;
  const chapter = chapters[chapterIndex];
  const nextChapter = chapters[chapterIndex + 1] ?? null;
  const index = tour?.step ?? 0;
  const step = chapter?.steps[index];

  // Before the first step moves the screen: where to come back to.
  useLayoutEffect(() => {
    if (!running) return;
    const goBack = rememberPlace();
    return () => {
      setMissing(new Set());
      goBack();
    };
  }, [running]);

  // The Strategy Card table lies over the board: out of sight unless the step is about it.
  const clearBoard = step !== undefined && !targetsOf(step).includes(TUTORIAL_TARGETS.strategyCards);
  useLayoutEffect(() => {
    if (!clearBoard) return;
    document.documentElement.setAttribute("data-tour-board", "");
    return () => document.documentElement.removeAttribute("data-tour-board");
  }, [clearBoard]);

  const view = useTourStep(step, find, ownFaction);
  const taskDone = useTourTask(step);

  const here = currentPlace();
  const available = (s: TourStep) =>
    s === step ? !view.missing : !missing.has(s) && stepAvailable(s, here, find);
  const before = chapter ? nextAvailableStep(chapter.steps, index, -1, available) : null;
  const after = chapter ? nextAvailableStep(chapter.steps, index, 1, available) : null;

  const leaveChapter = useCallback(() => {
    markChapterDone();
    if (nextChapter) startTour(nextChapter.id);
    else endTour(gameId);
  }, [markChapterDone, nextChapter, startTour, endTour, gameId]);

  const go = (d: 1 | -1) => {
    setDir(d);
    const next = d === 1 ? after : before;
    if (next !== null) setTourStep(next);
    else if (d === 1) leaveChapter();
  };

  // The region is not on this screen: on to the next step that has one.
  const skip = view.missing;
  useEffect(() => {
    if (!skip || !step) return;
    setMissing((known) => new Set(known).add(step));
    const next = (dir === 1 ? after : before) ?? (dir === 1 ? before : after);
    if (next !== null && next !== index) setTourStep(next);
    else if (nextChapter) startTour(nextChapter.id);
    else endTour(gameId);
  }, [skip, step]);

  // Newest closure for the key listener.
  const onArrow = useRef(go);
  onArrow.current = go;
  useEffect(() => {
    if (!running) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      if (isTyping(e.target) || document.querySelector(OPEN_POPUP)) return;
      onArrow.current(e.key === "ArrowRight" ? 1 : -1);
      // The tour owns these keys while it runs (the map must not scroll underneath).
      e.preventDefault();
      e.stopPropagation();
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [running, onArrow]);

  useEscapeLayer(
    ESCAPE_PRIORITY.takeover,
    (e) => {
      // First what the player opened while trying things out, then the tour.
      if (isTyping(e.target) || document.querySelector(OPEN_POPUP)) return false;
      if (useCleanViewStore.getState().clean) return false;
      endTour(gameId);
    },
    running,
  );

  const shown = chapter?.steps.filter(available) ?? [];

  return (
    <>
      {chapter && step && view.found && (
        <TutorialSpotlight
          key={chapter.id}
          target={view.el}
          variant={step.task ? "task" : "spotlight"}
          calloutAt={step.calloutAt}
          label={step.title}
        >
          <TourCallout
            chapter={chapter}
            step={step}
            position={shown.indexOf(step) + 1}
            total={shown.length}
            taskDone={taskDone}
            hasBack={before !== null}
            nextChapter={nextChapter?.title ?? null}
            last={after === null}
            onBack={() => go(-1)}
            onNext={() => go(1)}
            onClose={() => {
              if (after === null) markChapterDone();
              endTour(gameId);
            }}
            onSkipAll={() => skipAll(gameId)}
          />
        </TutorialSpotlight>
      )}
      {!running && tourOffered && <TourOffer gameId={gameId} />}
      <PulseRing />
    </>
  );
}
