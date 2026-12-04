import { create } from "zustand";

/** The tabs of the game page (`MAIN_TAB_CONFIGS`). */
export type MainTab = "map" | "objectives" | "general" | "player" | "players";

/**
 * Opening a tab of the game page from outside it (the screen tour). `GameMapPage` owns the tabs: it
 * reports the open one and follows a request; `nonce` lets the same tab be asked for again.
 */
type MainTabState = {
  current: MainTab;
  request: { tab: MainTab; nonce: number } | null;
  open: (tab: MainTab) => void;
};

export const useMainTabStore = create<MainTabState>((set, get) => ({
  current: "map",
  request: null,
  open: (tab) => set({ request: { tab, nonce: (get().request?.nonce ?? 0) + 1 } }),
}));
