import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { useParams } from "react-router-dom";
import {
  IconArrowLeft,
  IconArrowRight,
  IconCircle,
  IconCircleCheck,
  IconClock,
  IconPlayerPause,
  IconRoute,
} from "@tabler/icons-react";
import { Button, ESCAPE_PRIORITY, useEscapeLayer } from "@/ds";
import { DEFAULT_GAME_ID } from "@/config";
import { useCleanViewStore } from "@/domains/navigation/cleanView";
import { useViewerSeat } from "@/hooks/useViewerSeat";
import { useGameNeed } from "./gameNeed";
import { useDomSignals } from "./domSignals";
import {
  TUTORIAL_TARGETS,
  findTutorialTarget,
  findTutorialTargets,
} from "./targets";
import { Callout } from "./Callout";
import callout from "./Callout.module.css";
import { resolveGuideTargets } from "./guides/resolve";
import { TutorialSpotlight, type CalloutState } from "./TutorialSpotlight";
import { currentPlace, rememberPlace } from "./tourPlace";
import {
  TOUR_CHAPTERS,
  meanwhileChapter,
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
const OPEN_POPUP =
  '[role="dialog"][data-open], [role="alertdialog"][data-open]';

const defaultFind: TargetFinder = (id) => findTutorialTarget(id);

const isTyping = (target: EventTarget | null) =>
  target instanceof Element &&
  target.closest("input, textarea, select, [contenteditable='true']") !== null;

/** "Show me" / guide pointer: a pulse on every target, cleared after a moment or on any click. */
function PulseRing() {
  const pulseTargets = useTutorialStore((s) => s.pulseTargets);
  const clearPulse = useTutorialStore((s) => s.clearPulse);
  const any = pulseTargets.length > 0;

  useEffect(() => {
    if (!any) return;
    const timer = window.setTimeout(clearPulse, PULSE_MS);
    // Deferred, so the click that started the pulse ("Show me") does not clear it at once.
    const listen = window.setTimeout(
      () => window.addEventListener("pointerdown", clearPulse, true),
      0,
    );
    return () => {
      window.clearTimeout(timer);
      window.clearTimeout(listen);
      window.removeEventListener("pointerdown", clearPulse, true);
    };
  }, [any, clearPulse]);

  if (!any) return null;
  return (
    <TutorialSpotlight
      target={resolveGuideTargets(pulseTargets)}
      variant="pulse"
    />
  );
}

/** The tour folded to one bar while the game waits for the player. */
function TourPaused({
  text,
  onResume,
  onClose,
}: {
  text: string;
  onResume: () => void;
  onClose: () => void;
}) {
  return (
    <div
      className={styles.paused}
      role="status"
      aria-live="polite"
      aria-label="Tour paused"
    >
      <IconPlayerPause
        size={16}
        className={styles.offerIcon}
        aria-hidden="true"
      />
      <p className={styles.offerText}>{text}</p>
      <div className={styles.offerActions}>
        <Button variant="subtle" size="xs" onClick={onClose}>
          Close
        </Button>
        <Button variant="default" size="xs" onClick={onResume}>
          Resume
        </Button>
      </div>
    </div>
  );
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
        {resumed
          ? "Go on with the tour of the screen?"
          : "Take a tour of the screen, in short chapters?"}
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
  meanwhile,
  state,
  onBack,
  onNext,
  onClose,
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
  /** The step waits for the player's turn: the chapter to play until then. */
  meanwhile: string | null;
  state: CalloutState;
  onBack: () => void;
  onNext: () => void;
  onClose: () => void;
}) {
  const TaskIcon = taskDone ? IconCircleCheck : IconCircle;
  const next = meanwhile
    ? `Meanwhile: ${meanwhile}`
    : last
      ? nextChapter
        ? `Next: ${nextChapter}`
        : "Finish"
      : "Next";
  /** The folded line is one line: there a short label, and the same two buttons. */
  const foldedNext = last && !nextChapter ? "Finish" : "Next";
  const back = (
    <Button
      variant="default"
      size="xs"
      disabled={!hasBack}
      leftSection={<IconArrowLeft size={14} aria-hidden="true" />}
      onClick={onBack}
    >
      Back
    </Button>
  );
  const forward = (label: string) => (
    <Button
      size="xs"
      rightSection={
        label === "Finish" ? undefined : <IconArrowRight size={14} aria-hidden="true" />
      }
      onClick={onNext}
    >
      {label}
    </Button>
  );
  return (
    <Callout
      kicker={chapter.title}
      position={position}
      total={total}
      title={step.title}
      foldedText={
        step.task && !taskDone ? `Try it: ${step.task.label}` : step.title
      }
      state={state}
      closeLabel="Close tour"
      onClose={onClose}
      actions={
        <>
          {back}
          {forward(next)}
        </>
      }
      foldedActions={
        <>
          {back}
          {forward(foldedNext)}
        </>
      }
    >
      <p className={callout.body}>{step.body}</p>
      {step.task && (
        <p
          className={callout.task}
          role="status"
          data-done={taskDone || undefined}
        >
          <TaskIcon size={16} aria-hidden="true" />
          <span>
            {taskDone ? "Done: " : "Try it: "}
            {step.task.label}
          </span>
        </p>
      )}
      {meanwhile && (
        <p className={callout.task} role="note">
          <IconClock size={16} aria-hidden="true" />
          <span>This goes on when it is your turn.</span>
        </p>
      )}
    </Callout>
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
  const offerTourIfFirstVisit = useTutorialStore(
    (s) => s.offerTourIfFirstVisit,
  );
  const startTour = useTutorialStore((s) => s.startTour);
  const setTourStep = useTutorialStore((s) => s.setTourStep);
  const markChapterDone = useTutorialStore((s) => s.markChapterDone);
  const endTour = useTutorialStore((s) => s.endTour);
  const setTourReady = useTutorialStore((s) => s.setTourReady);
  const withdrawOffer = useTutorialStore((s) => s.withdrawOffer);
  const setTourPaused = useTutorialStore((s) => s.setTourPaused);
  const setTourShown = useTutorialStore((s) => s.setTourShown);
  const parked = useTutorialStore((s) => s.parked);
  const parkTour = useTutorialStore((s) => s.parkTour);
  const unparkTour = useTutorialStore((s) => s.unparkTour);
  const tourDone = useTutorialStore((s) => s.tourDone);
  const { need: asksNow, owes, offer: offerNow, free } = useGameNeed();
  /** The need the tour may run through: the one it started with, or the one Resume allowed. */
  const [allowedNeed, setAllowedNeed] = useState<string | null>(null);
  const wasRunning = useRef(false);
  const running = tour !== null;
  const signals = useDomSignals();
  /**
   * A "Try it" step is not interrupted by the window its own task opens (the dossier of a
   * right-click, the Chronicle). Any other window that asks for an answer - a decision seen
   * on screen only included - pauses the tour all the same.
   */
  const taskStep =
    chapters.find((c) => c.id === tour?.chapter)?.steps[tour?.step ?? 0]?.task ?? null;
  const onlyQuietWindows = signals.windows.every((window) => !window.asks);
  const tried =
    taskStep != null &&
    onlyQuietWindows &&
    (!owes || (free && asksNow?.kind !== "decision"));
  const need = tried ? null : asksNow;
  const paused = running && need != null && need.key !== allowedNeed;
  const active = running && !paused;
  /** Direction of the last move, so that a missing region is skipped the same way. */
  const [dir, setDir] = useState<1 | -1>(1);
  /** Steps whose region was not there when the tour arrived. */
  const [missing, setMissing] = useState<ReadonlySet<TourStep>>(new Set());

  useEffect(() => {
    setTourReady(true);
    return () => setTourReady(false);
  }, [setTourReady]);

  // A new tour starts on whatever the game asks right then - but only a turn need the tour
  // may run through; a decision that is already waiting keeps the tour paused.
  useEffect(() => {
    if (!running) {
      if (allowedNeed !== null) setAllowedNeed(null);
    } else if (!wasRunning.current) {
      setAllowedNeed(need != null && free ? need.key : null);
    } else if (free && need?.kind === "turn" && allowedNeed === null) {
      // The tour waited for the player's turn (a pick, a speaker's Next phase): now it is
      // here, so go on by itself - the player does not have to press Resume.
      setAllowedNeed(need.key);
    } else if (need == null && allowedNeed !== null) {
      setAllowedNeed(null);
    }
    wasRunning.current = running;
  }, [running, need?.key, free, allowedNeed]);

  // The latest answer for the offer timer, so a game update does not restart the wait.
  const offerMayShow = useRef(offerNow);
  offerMayShow.current = offerNow;

  // The game needs the player: the offer steps aside and comes back when they are free again.
  useEffect(() => {
    if (tourOffered && !offerNow) withdrawOffer();
  }, [tourOffered, offerNow, withdrawOffer]);

  useEffect(() => {
    if (tourOffered) return;
    let timer: number | undefined;
    const offer = () => {
      if (!offerMayShow.current || document.querySelector(COVERED)) {
        timer = window.setTimeout(offer, OFFER_DELAY_MS);
      } else offerTourIfFirstVisit(gameId);
    };
    if (offerDelayMs <= 0) offer();
    else timer = window.setTimeout(offer, offerDelayMs);
    return () => window.clearTimeout(timer);
  }, [gameId, offerDelayMs, offerTourIfFirstVisit, tourOffered]);

  useEffect(() => {
    setTourPaused(paused);
    return () => setTourPaused(false);
  }, [paused, setTourPaused]);

  const chapterIndex = tour
    ? chapters.findIndex((c) => c.id === tour.chapter)
    : -1;
  const chapter = chapters[chapterIndex];
  const index = tour?.step ?? 0;
  const step = chapter?.steps[index];
  // The step waits for the player's turn; what only looks around comes first.
  const meanwhile =
    chapter && step?.needsTurn && !free
      ? meanwhileChapter(chapters, chapter.id, tourDone)
      : null;
  // While a chapter waits, the ones that follow only look around.
  const nextChapter = parked
    ? chapter
      ? meanwhileChapter(chapters, parked.chapter, [...tourDone, chapter.id])
      : null
    : (chapters[chapterIndex + 1] ?? null);

  // The player's turn has come: back to the step that waited for it.
  useEffect(() => {
    if (parked && free) unparkTour();
  }, [parked, free, unparkTour]);

  // Before the first step moves the screen: where to come back to. Pausing goes back too.
  useLayoutEffect(() => {
    if (!active) return;
    const goBack = rememberPlace();
    return () => {
      setMissing(new Set());
      goBack();
    };
  }, [active]);

  // The Strategy Card table lies over the board: out of sight unless the step is about it -
  // and never while the player at the screen still owes the game an answer.
  const clearBoard =
    active &&
    need == null &&
    step !== undefined &&
    !targetsOf(step).includes(TUTORIAL_TARGETS.strategyCardChoice);
  useLayoutEffect(() => {
    if (!clearBoard) return;
    document.documentElement.setAttribute("data-tour-board", "");
    return () => document.documentElement.removeAttribute("data-tour-board");
  }, [clearBoard]);

  const view = useTourStep(active ? step : undefined, find, ownFaction);
  const taskDone = useTourTask(active ? step : undefined);

  // What this component really draws: the tour callout or the first-visit offer. The live guide
  // steps aside only for that, not for a running tour whose region is not on screen.
  const drawing = Boolean(
    (active && chapter != null && step != null && view.found) || (!running && tourOffered),
  );
  useEffect(() => setTourShown(drawing), [drawing, setTourShown]);
  useEffect(() => () => setTourShown(false), [setTourShown]);

  const here = currentPlace();
  const available = (s: TourStep) =>
    s === step
      ? !view.missing
      : !missing.has(s) && stepAvailable(s, here, find);
  const before = chapter
    ? nextAvailableStep(chapter.steps, index, -1, available)
    : null;
  const after = chapter
    ? nextAvailableStep(chapter.steps, index, 1, available)
    : null;

  const leaveChapter = useCallback(() => {
    markChapterDone();
    if (nextChapter) startTour(nextChapter.id);
    else if (parked) useTutorialStore.setState({ tour: null });
    else endTour(gameId);
  }, [markChapterDone, nextChapter, parked, startTour, endTour, gameId]);

  const go = (d: 1 | -1) => {
    if (d === 1 && meanwhile) {
      parkTour(meanwhile.id);
      return;
    }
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
    if (!active) return;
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
  }, [active, onArrow]);

  useEscapeLayer(
    ESCAPE_PRIORITY.takeover,
    (e) => {
      // First what the player opened while trying things out, then the tour.
      if (isTyping(e.target) || document.querySelector(OPEN_POPUP))
        return false;
      if (useCleanViewStore.getState().clean) return false;
      endTour(gameId);
    },
    active,
  );

  const shown = chapter?.steps.filter(available) ?? [];
  // The region itself, its siblings (all tabs of the hand) and what belongs to it.
  const group = step
    ? findTutorialTargets(
        targetsOf(step).find((id) => find(id) === view.el) ??
          TUTORIAL_TARGETS.map,
      )
    : [];
  const also = (step?.also ?? []).flatMap((id) => find(id) ?? []);
  const ringed = view.el
    ? [
        ...new Set([
          view.el,
          ...(group.includes(view.el) ? group : []),
          ...also,
        ]),
      ]
    : also;

  return (
    <>
      {active && chapter && step && view.found && (
        <TutorialSpotlight
          target={ringed}
          variant={step.task ? "task" : "spotlight"}
          step={`${chapter.id}:${step.id}`}
          label={step.title}
          aboveWindows={tried}
        >
          {(state) => (
            <TourCallout
              chapter={chapter}
              step={step}
              position={shown.indexOf(step) + 1}
              total={shown.length}
              taskDone={taskDone}
              hasBack={before !== null}
              nextChapter={nextChapter?.title ?? null}
              last={after === null}
              meanwhile={meanwhile?.title ?? null}
              state={state}
              onBack={() => go(-1)}
              onNext={() => go(1)}
              onClose={() => {
                if (after === null) markChapterDone();
                endTour(gameId);
              }}
            />
          )}
        </TutorialSpotlight>
      )}
      {paused && (
        <TourPaused
          text={
            parked && free
              ? "Your turn: the tour can go on where it waited"
              : owes
                ? "Tour paused: the game needs you"
                : "Tour paused: a window is open"
          }
          onResume={() => {
            setAllowedNeed(need?.key ?? null);
            if (parked && free) unparkTour();
          }}
          onClose={() => endTour(gameId)}
        />
      )}
      {!running && tourOffered && <TourOffer gameId={gameId} />}
      <PulseRing />
    </>
  );
}
