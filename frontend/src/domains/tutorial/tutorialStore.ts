import { create } from "zustand";
import type { ChapterId } from "./tutorialContent";
import type { TutorialTargetId } from "./targets";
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

/** First-time milestone tips (Layer 3). */
export type MilestoneId =
  | "strategy-pick"
  | "tactical-activation"
  | "cargo"
  | "secondary"
  | "combat"
  | "production";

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
  /** Finished tour chapters (persisted). */
  tourDone: TourChapterId[];
  /** A game is on screen, so the tour has something to show (not so in the main menu). */
  tourReady: boolean;
  /** The first-visit "Take the tour?" offer is showing. */
  tourOffered: boolean;
  /** Game ids whose tour was already offered/taken (persisted). */
  tourSeenGames: string[];
  /** "Skip all" was chosen: no offers, no milestone tips (persisted). */
  tipsDisabled: boolean;
  /** Milestone tips already dismissed (persisted). */
  seenTips: string[];
  /** Target currently pulsing ("Show me" / milestone tip); null = none. */
  pulseTarget: TutorialTargetId | null;

  openGuide: (chapter?: ChapterId) => void;
  closeGuide: () => void;
  setCoachOpen: (open: boolean) => void;

  /** On entering a game: show the tour offer once per game, unless tips are disabled. */
  offerTourIfFirstVisit: (gameId: string) => void;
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
  markTipSeen: (id: MilestoneId) => void;
  pulse: (target: TutorialTargetId) => void;
  clearPulse: () => void;
  setTourReady: (ready: boolean) => void;
};

/** Tutorial: How to play window, "What now?" coach, screen tour and milestone tips. */
export const useTutorialStore = create<TutorialState>((set, get) => ({
  chapter: null,
  coachOpen: read(COACH_KEY) !== "closed",
  tour: null,
  tourDone: readList(TOUR_DONE_KEY).filter((id): id is TourChapterId =>
    TOUR_CHAPTERS.some((c) => c.id === id),
  ),
  tourReady: false,
  tourOffered: false,
  tourSeenGames: readList(TOUR_SEEN_KEY),
  tipsDisabled: read(TIPS_OFF_KEY) === "1",
  seenTips: readList(TIPS_SEEN_KEY),
  pulseTarget: null,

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
    set({ tour: null, tourOffered: false, tourSeenGames });
  },
  skipAll: (gameId) => {
    get().endTour(gameId);
    write(TIPS_OFF_KEY, "1");
    set({ tipsDisabled: true, pulseTarget: null });
  },
  restartTour: () => {
    write(TIPS_OFF_KEY, "0");
    writeList(TIPS_SEEN_KEY, []);
    writeList(TOUR_DONE_KEY, []);
    set({ tipsDisabled: false, seenTips: [], tourDone: [] });
    get().startTour();
  },
  markTipSeen: (id) => {
    const seen = get().seenTips;
    if (seen.includes(id)) return;
    const seenTips = [...seen, id];
    writeList(TIPS_SEEN_KEY, seenTips);
    set({ seenTips });
  },
  pulse: (pulseTarget) => set({ pulseTarget }),
  clearPulse: () => set({ pulseTarget: null }),
  setTourReady: (tourReady) => set(tourReady ? { tourReady } : { tourReady, tour: null, tourOffered: false }),
}));
