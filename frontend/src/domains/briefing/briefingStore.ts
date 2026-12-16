import { create } from "zustand";

/**
 * Which faction's briefing window is open (at most one). Auto-open and the faction
 * sheet's "Briefing" button both go through here so the window itself mounts once.
 */
type BriefingState = {
  openFactionId: string | null;
  openBriefing: (factionId: string) => void;
  closeBriefing: () => void;
};

export const useBriefingStore = create<BriefingState>((set) => ({
  openFactionId: null,
  openBriefing: (factionId) => set({ openFactionId: factionId }),
  closeBriefing: () => set({ openFactionId: null }),
}));
