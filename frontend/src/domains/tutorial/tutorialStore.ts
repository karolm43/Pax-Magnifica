import { create } from "zustand";
import type { ChapterId } from "./tutorialContent";
import type { TutorialTargetId } from "./targets";
import type { GuideId, GuideTarget } from "./guides/types";
import { TOUR_CHAPTERS, type TourChapterId } from "./tourSteps";

const COACH_KEY = "tutorial:coach";
/** Game ids whose screen tour was offered (finished, dismissed or skipped). */
const TOUR_SEEN_KEY = "tutorial:tour-seen";
/** Finished chapters of the screen tour. */
const TOUR_DONE_KEY = "tutorial:tour-done";
/** "Skip all": no tour offer and no first-time milestone tips. */
const TIPS_OFF_KEY = "tutorial:tips-off";
/** Milestone tip ids already shown and dismissed. */
const TIPS_SEEN_KEY = "tutorial:tips-seen";

/** Seen live guides and old milestone tips (both series live under the same ids). */
export type MilestoneId = GuideId;

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null; // no localStorage access: fall back to defaults
  }
}

function write(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* choice not remembered — the tutorial still works for this session */
  }
}

function readList(key: string): string[] {
  try {
    const parsed: unknown = JSON.parse(read(key) ?? "[]");
    return Array.isArray(parsed) ? parsed.filter((x): x is string => typeof x === "string") : [];
  } catch {
    return [];
  }
}

function writeList(key: string, list: string[]): void {
  write(key, JSON.stringify(list));
}

type TutorialState = {
  /** Open chapter of the How to play window; null = closed. */
  chapter: ChapterId | null;
  /** "What now?" section expanded (true) or collapsed. */
  coachOpen: boolean;

  /** Screen tour: the chapter being played and the index of its step; null = not running. */
  tour: { chapter: TourChapterId; step: number } | null;
  /** The game needs the player: the tour is folded and the live guide may help them. */
  tourPaused: boolean;
  /** Finished tour chapters (persisted). */
  tourDone: TourChapterId[];
  /** A game is on screen, so the tour has something to show (not so in the main menu). */
  tourReady: boolean;
  /** The first-visit "Take the tour?" offer is showing. */
  tourOffered: boolean;
  /** The tour really draws something now (its callout or the offer): the live guide steps aside. */
  tourShown: boolean;
  /** Game ids whose tour was already offered/taken (persisted). */
  tourSeenGames: string[];
  /** "Skip all" was chosen: no offers, no live guides (persisted). */
  tipsDisabled: boolean;
  /** Guides already finished or closed (persisted as `string[]`: old ids still read). */
  seenTips: string[];
  /** The guide of this moment, seen or not: what "Show me" opens; null = none applies. */
  moment: GuideId | null;
  /** The guide "Show me" asked for, and when. */
  asked: { id: GuideId; at: number } | null;
  /** A step that needs the player's turn: the tour goes on there, other chapters come first. */
  parked: { chapter: TourChapterId; step: number } | null;
  /** Region target currently pulsing ("Show me" / guide tip); null = none. */
  pulseTarget: TutorialTargetId | null;
  /** Every target of the last "Show me" (regions and board places). */
  pulseTargets: GuideTarget[];

  openGuide: (chapter?: ChapterId) => void;
  closeGuide: () => void;
  setCoachOpen: (open: boolean) => void;

  /** On entering a game: show the tour offer once per game, unless tips are disabled. */
  offerTourIfFirstVisit: (gameId: string) => void;
  /** The game needs the player: the offer comes back later. */
  withdrawOffer: () => void;
  /** Plays one chapter; without an id the first unfinished one. */
  startTour: (chapter?: TourChapterId) => void;
  setTourStep: (step: number) => void;
  /** The running chapter was played to its end. */
  markChapterDone: () => void;
  /** Finish or dismiss the tour (and the offer); remembers the game as seen. */
  endTour: (gameId?: string) => void;
  /** Dismiss the tour, the offer and every milestone tip, permanently. */
  skipAll: (gameId?: string) => void;
  /** Replay everything: re-enable tips, forget seen tips and chapters, start the first chapter. */
  restartTour: () => void;
  /**
   * The training game starts: the live guides count as unseen again and tips are on, so a
   * player who has played before still gets the first-round guide (T-0047).
   */
  beginTrainingGame: () => void;
  markTipSeen: (id: GuideId) => void;
  setMoment: (id: GuideId | null) => void;
  askGuide: (id: GuideId) => void;
  clearAsked: () => void;
  /** Leaves the current step for the player's turn and plays another chapter meanwhile. */
  parkTour: (meanwhile: TourChapterId) => void;
  /** Back to the step that waited for the player's turn. */
  unparkTour: () => void;
  pulse: (target: TutorialTargetId) => void;
  /** "Show me": ring every target of the current guide step. */
  pulseMany: (targets: GuideTarget[]) => void;
  clearPulse: () => void;
  setTourReady: (ready: boolean) => void;
  setTourPaused: (paused: boolean) => void;
  /** What the screen tour really draws right now (its callout or the offer). */
  setTourShown: (shown: boolean) => void;
  /** Settings switch "Tutorial tips": on again after "Skip all". */
  setTipsEnabled: (enabled: boolean) => void;
};

/** Tutorial: How to play window, "What now?" coach, screen tour and milestone tips. */
export const useTutorialStore = create<TutorialState>((set, get) => ({
  chapter: null,
  coachOpen: read(COACH_KEY) !== "closed",
  tour: null,
  tourPaused: false,
  tourDone: readList(TOUR_DONE_KEY).filter((id): id is TourChapterId =>
    TOUR_CHAPTERS.some((c) => c.id === id),
  ),
  tourReady: false,
  tourOffered: false,
  tourShown: false,
  tourSeenGames: readList(TOUR_SEEN_KEY),
  tipsDisabled: read(TIPS_OFF_KEY) === "1",
  seenTips: readList(TIPS_SEEN_KEY),
  moment: null,
  asked: null,
  parked: null,
  pulseTarget: null,
  pulseTargets: [],

  openGuide: (chapter = "goal") => set({ chapter }),
  closeGuide: () => set({ chapter: null }),
  setCoachOpen: (coachOpen) => {
    write(COACH_KEY, coachOpen ? "open" : "closed");
    set({ coachOpen });
  },

  offerTourIfFirstVisit: (gameId) => {
    const s = get();
    if (s.tipsDisabled || s.tour != null || s.tourSeenGames.includes(gameId)) return;
    set({ tourOffered: true });
  },
  withdrawOffer: () => set({ tourOffered: false }),
  startTour: (id) => {
    const done = get().tourDone;
    const chapter = id ?? (TOUR_CHAPTERS.find((c) => !done.includes(c.id)) ?? TOUR_CHAPTERS[0]).id;
    set({ tour: { chapter, step: 0 }, tourOffered: false, chapter: null });
  },
  setTourStep: (step) => {
    const tour = get().tour;
    if (tour) set({ tour: { ...tour, step: Math.max(0, step) } });
  },
  markChapterDone: () => {
    const { tour, tourDone: done } = get();
    if (!tour || done.includes(tour.chapter)) return;
    const tourDone = [...done, tour.chapter];
    writeList(TOUR_DONE_KEY, tourDone);
    set({ tourDone });
  },
  endTour: (gameId) => {
    const seen = get().tourSeenGames;
    const tourSeenGames = gameId && !seen.includes(gameId) ? [...seen, gameId] : seen;
    writeList(TOUR_SEEN_KEY, tourSeenGames);
    set({ tour: null, tourOffered: false, parked: null, tourSeenGames });
  },
  skipAll: (gameId) => {
    get().endTour(gameId);
    write(TIPS_OFF_KEY, "1");
    set({ tipsDisabled: true, pulseTarget: null, pulseTargets: [] });
  },
  restartTour: () => {
    write(TIPS_OFF_KEY, "0");
    writeList(TIPS_SEEN_KEY, []);
    writeList(TOUR_DONE_KEY, []);
    // The offer comes back in every game too, not only in one that was never offered.
    writeList(TOUR_SEEN_KEY, []);
    set({
      tipsDisabled: false,
      seenTips: [],
      tourDone: [],
      tourSeenGames: [],
      tourOffered: false,
      parked: null,
      pulseTarget: null,
      pulseTargets: [],
    });
    get().startTour();
  },
  setTipsEnabled: (enabled) => {
    write(TIPS_OFF_KEY, enabled ? "0" : "1");
    set({ tipsDisabled: !enabled, pulseTarget: null, pulseTargets: [] });
  },
  beginTrainingGame: () => {
    write(TIPS_OFF_KEY, "0");
    writeList(TIPS_SEEN_KEY, []);
    set({
      tipsDisabled: false,
      seenTips: [],
      moment: null,
      asked: null,
      pulseTarget: null,
      pulseTargets: [],
    });
  },
  markTipSeen: (id) => {
    const seen = get().seenTips;
    if (seen.includes(id)) return;
    const seenTips = [...seen, id];
    writeList(TIPS_SEEN_KEY, seenTips);
    set({ seenTips });
  },
  setMoment: (moment) => set((s) => (s.moment === moment ? s : { moment })),
  askGuide: (id) => set((s) => ({ asked: { id, at: (s.asked?.at ?? 0) + 1 } })),
  clearAsked: () => set((s) => (s.asked === null ? s : { asked: null })),
  parkTour: (meanwhile) => set((s) => ({ parked: s.tour, tour: { chapter: meanwhile, step: 0 } })),
  unparkTour: () => set((s) => (s.parked ? { tour: s.parked, parked: null, tourOffered: false } : s)),
  pulse: (target) => set({ pulseTarget: target, pulseTargets: [{ kind: "region", id: target }] }),
  pulseMany: (targets) => {
    const first = targets.find((target) => target.kind === "region");
    set({
      pulseTarget: first?.kind === "region" ? first.id : null,
      pulseTargets: targets,
    });
  },
  clearPulse: () => set({ pulseTarget: null, pulseTargets: [] }),
  setTourPaused: (tourPaused) => set((s) => (s.tourPaused === tourPaused ? s : { tourPaused })),
  setTourShown: (tourShown) => set((s) => (s.tourShown === tourShown ? s : { tourShown })),
  setTourReady: (tourReady) => set(tourReady ? { tourReady } : { tourReady, tour: null, tourOffered: false }),
}));
