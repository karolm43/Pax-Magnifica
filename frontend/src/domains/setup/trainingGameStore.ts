/**
 * The shared request behind both "Training game" entries (the main menu and the guide). It asks
 * before replacing any running game - solo games included - and otherwise starts at once.
 */
import { create } from "zustand";
import { hasRunningGame, startTrainingGame } from "./trainingGame";

const MESSAGE = (error: unknown): string =>
  error instanceof Error ? error.message : String(error);

type TrainingGameState = {
  /** The "a game is running" question is showing. */
  open: boolean;
  /** A request is in flight (checking the saves or creating the game). */
  busy: boolean;
  /** What went wrong, shown in the question. */
  error: string | null;
  /** Ask first when a game runs; otherwise start at once. */
  request: () => Promise<void>;
  /** Start after the question was accepted. */
  confirm: () => Promise<void>;
  cancel: () => void;
};

/** One request for both entries; `TrainingGamePrompt` is mounted once for both. */
export const useTrainingGameStore = create<TrainingGameState>((set, get) => {
  const start = async () => {
    set({ busy: true, error: null });
    try {
      await startTrainingGame();
      // The page goes to the new game; a reset here only keeps a surviving test tidy.
      set({ busy: false, open: false });
    } catch (error) {
      set({ busy: false, open: true, error: MESSAGE(error) });
    }
  };
  return {
    open: false,
    busy: false,
    error: null,
    request: async () => {
      if (get().busy) return;
      set({ busy: true, error: null });
      let running = false;
      try {
        running = await hasRunningGame();
      } catch (error) {
        set({ busy: false, open: true, error: MESSAGE(error) });
        return;
      }
      if (running) {
        set({ busy: false, open: true });
        return;
      }
      await start();
    },
    confirm: async () => {
      if (!get().busy) await start();
    },
    cancel: () => set({ open: false, busy: false, error: null }),
  };
});
