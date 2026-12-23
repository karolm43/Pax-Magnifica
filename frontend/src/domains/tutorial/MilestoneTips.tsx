import { useEffect, useRef, useState } from "react";
import { useDiceGate } from "@/domains/dice/diceGate";
import { useMainTabStore } from "@/domains/navigation/mainTabStore";
import { IconCircleCheck } from "@tabler/icons-react";
import { Button } from "@/ds";
import { Callout, Ticks } from "./Callout";
import { pendingGuide } from "./guides/engine";
import { resolveGuideTargets } from "./guides/resolve";
import type { GuideTarget } from "./guides/types";
import { useGuideWorld } from "./guides/useGuideWorld";
import { useLiveGuide } from "./guides/useLiveGuide";
import { TutorialSpotlight } from "./TutorialSpotlight";
import { useTutorialStore } from "./tutorialStore";
import styles from "./Callout.module.css";

/** How often the targets are looked up: windows mount late, the board changes. */
const LOOKUP_MS = 200;
/** How long the last word stays after the last tick. */
const FINISHED_MS = 2200;

const NO_ELEMENTS: HTMLElement[] = [];

/** The elements of the step's targets, followed while the screen changes. */
function useElements(targets: GuideTarget[] | null): HTMLElement[] {
  const [elements, setElements] = useState<HTMLElement[]>(NO_ELEMENTS);
  const latest = useRef(targets);
  latest.current = targets;
  const key = targets?.map((target) => `${target.kind}:${target.id}`).join() ?? null;
  useEffect(() => {
    const look = () =>
      setElements((prev) => {
        const next = latest.current ? resolveGuideTargets(latest.current) : NO_ELEMENTS;
        return prev.length === next.length && prev.every((el, i) => el === next[i]) ? prev : next;
      });
    look();
    if (key === null) return;
    const timer = window.setInterval(look, LOOKUP_MS);
    return () => window.clearInterval(timer);
  }, [key]);
  return elements;
}

/** The title of a guide the player has just finished (not closed), for a moment. */
function useFinished(current: { id: string; title: string } | null, closed: { current: string | null }) {
  const seenTips = useTutorialStore((s) => s.seenTips);
  const [finished, setFinished] = useState<string | null>(null);
  const last = useRef(current);
  const id = current?.id ?? null;
  // It leaves the screen first and is written down as seen right after.
  useEffect(() => {
    if (current) last.current = current;
    else if (last.current && seenTips.includes(last.current.id)) {
      if (closed.current !== last.current.id) setFinished(last.current.title);
      closed.current = null;
      last.current = null;
    }
  }, [id, seenTips, closed]);
  useEffect(() => {
    if (finished === null) return;
    const timer = window.setTimeout(() => setFinished(null), FINISHED_MS);
    return () => window.clearTimeout(timer);
  }, [finished]);
  return id === null ? finished : null;
}

/**
 * Live guide (Layer 3): one guide per moment, a short list that ticks itself off when the player
 * does it. What the current step talks about stays ringed for as long as the step lasts. Never
 * shown with tips disabled (except on "Show me") or while the screen tour runs or is offered.
 */
export function MilestoneTips() {
  const world = useGuideWorld();
  const scenePlaying = useDiceGate((s) => s.scene);
  const touring = useTutorialStore((s) => s.tourShown);
  const markTipSeen = useTutorialStore((s) => s.markTipSeen);
  const clearAsked = useTutorialStore((s) => s.clearAsked);
  const setMoment = useTutorialStore((s) => s.setMoment);
  const asked = useTutorialStore((s) => s.asked);

  // "Show me" in "What now?" opens the guide of this moment, seen or not.
  const moment = pendingGuide(world, [])?.id ?? null;
  useEffect(() => setMoment(moment), [moment, setMoment]);
  useEffect(() => () => setMoment(null), [setMoment]);

  const onMap = useMainTabStore((s) => s.current === "map");
  const live = useLiveGuide(world, !touring, onMap);
  const elements = useElements(live ? live.step.targets(world) : null);
  const closed = useRef<string | null>(null);
  const finished = useFinished(live?.guide ?? null, closed);

  // On another page only next to what it talks about: a panel docked on the map is out of sight there.
  if (scenePlaying || (!onMap && elements.length === 0)) return null;
  if (!live) {
    if (finished === null || touring) return null;
    return (
      <TutorialSpotlight target={null} variant="task" step="finished" role="status" label="Done">
        <span className={styles.finished}>
          <IconCircleCheck size={18} aria-hidden="true" /> {finished}: done
        </span>
      </TutorialSpotlight>
    );
  }

  const { guide, step, shown } = live;
  const close = () => {
    closed.current = guide.id;
    markTipSeen(guide.id);
    clearAsked();
  };
  return (
    <TutorialSpotlight
      target={elements}
      variant="task"
      step={`${guide.id}:${live.index}:${asked?.at ?? 0}`}
      label={guide.title}
      hideCovered
    >
      {(state) => (
        <Callout
          kicker="Guide"
          position={shown.findIndex((s) => s.current) + 1}
          total={shown.length}
          title={guide.title}
          foldedText={step.short ?? step.text}
          state={state}
          closeLabel="Close guide"
          onClose={close}
          actions={
            <Button variant="default" size="xs" onClick={close}>
              Got it
            </Button>
          }
        >
          <Ticks
            items={shown.map((s) => ({
              key: s.index,
              text: s.step.text,
              done: s.done,
              current: s.current,
            }))}
          />
        </Callout>
      )}
    </TutorialSpotlight>
  );
}
