/*
 * What THIS screen shows of the speaker's reveal (T-0944). The state with the new objective arrives
 * at once, but the card in the status panel needs a moment to turn: until its front is seen the
 * rest of the screen (Activity, notices, the objectives below the map) keeps the name to itself.
 * A screen without the panel never holds anything. Written only by `StatusPhasePanel`.
 */
import { useLayoutEffect, type RefObject } from "react";
import { create } from "zustand";
import type { ActivityFeed } from "@/api/boardQueries";
import type { GameData } from "@/entities/game/types";

/** `late`: the page did not see the card face down, so what came after the reveal is old news. */
type Held = { round: number; late: boolean };

export const useRevealScreen = create<{
  held: Held | null;
  /** The open card waits for this viewer's "Continue". */
  cardOpen: boolean;
}>(() => ({ held: null, cardOpen: false }));

const release = () => {
  if (useRevealScreen.getState().held) useRevealScreen.setState({ held: null });
};

/** Longer than the turn itself: a tab in the background or a stopped animation keeps nobody waiting. */
export const TURN_LIMIT_MS = 3000;

/**
 * Holds the name while the card in `panel` lies face down or turns. No animation (reduced motion,
 * hidden panel), a closed card and an unmounted panel let it go at once.
 */
export function useHeldReveal(
  panel: RefObject<HTMLElement | null>,
  { round, faceDown, card, ready }: { round?: number; faceDown: boolean; card?: string; ready: boolean },
): void {
  useLayoutEffect(() => {
    if (round == null || (!faceDown && !card)) return release();
    const { held } = useRevealScreen.getState();
    if (held?.round !== round) useRevealScreen.setState({ held: { round, late: !faceDown } });
    if (faceDown || !ready) return;
    const turn = panel.current?.querySelector("article")?.getAnimations?.({ subtree: true })[0];
    if (!turn) return release();
    let current = true;
    const done = () => { if (current) release(); };
    const limit = window.setTimeout(done, TURN_LIMIT_MS);
    turn.finished.then(done, done);
    return () => {
      current = false;
      window.clearTimeout(limit);
    };
  }, [panel, round, faceDown, card, ready]);
  useLayoutEffect(() => release, []);

  const cardOpen = card !== undefined;
  useLayoutEffect(() => {
    useRevealScreen.setState({ cardOpen });
    return () => useRevealScreen.setState({ cardOpen: false });
  }, [cardOpen]);
}

/** The status step as this screen shows it: the open card comes before the step of the table. */
export function useShownStatusStep(step: string | null | undefined): string | null {
  const cardOpen = useRevealScreen((s) => s.cardOpen);
  return cardOpen ? "READ_OBJECTIVE" : (step ?? null);
}

/** The feed as it was before the held reveal (late page: without the line of the reveal). */
export function feedBeforeReveal(feed: ActivityFeed, held: Held | null): ActivityFeed {
  const reveal = held && feed.entries.find(
    ({ activity }) => activity.action === "objective.reveal" && activity.round === held.round,
  );
  if (!reveal) return feed;
  if (held.late) return { ...feed, entries: feed.entries.filter((entry) => entry !== reveal) };
  return {
    ...feed,
    entries: feed.entries.filter((entry) => entry.seq < reveal.seq),
    current_seq: feed.current_seq === null ? null : Math.min(feed.current_seq, reveal.seq - 1),
  };
}

/** The game data with the objective `key` still face down on the table. */
export function dataBeforeReveal(data: GameData | undefined, key: unknown): GameData | undefined {
  if (!data || !key) return data;
  const cover = (list: NonNullable<GameData["objectives"]>["allObjectives"]) =>
    list.map((objective) =>
      objective.key === key
        ? { ...objective, key: "UNREVEALED_HELD", name: "UNREVEALED", revealed: false, progressThreshold: 0, factionProgress: {} }
        : objective,
    );
  return {
    ...data,
    objectives: data.objectives && {
      ...data.objectives,
      stage1Objectives: cover(data.objectives.stage1Objectives),
      stage2Objectives: cover(data.objectives.stage2Objectives),
      allObjectives: cover(data.objectives.allObjectives),
    },
    playerScoreBreakdowns: data.playerScoreBreakdowns && Object.fromEntries(
      Object.entries(data.playerScoreBreakdowns).map(([faction, breakdown]) => [
        faction,
        { ...breakdown, entries: breakdown.entries.filter((entry) => entry.objectiveKey !== key) },
      ]),
    ),
  };
}
