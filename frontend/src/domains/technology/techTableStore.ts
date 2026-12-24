import { create } from "zustand";

/**
 * The whole table's technologies, open for reading from anywhere (the top bar, the Objectives page, the search).
 * While a research window is on screen it shows them itself, as its second view: there is never a second scene.
 */
type TechTableState = {
  open: boolean;
  /** The technology whose card is read. */
  selected: string | null;
  /** Research windows on screen. */
  hosts: number;
  show: (techId?: string) => void;
  close: () => void;
  /** A research window appears: it starts with the research, whatever was read before. Returns the clean-up. */
  host: () => () => void;
};

export const useTechTableStore = create<TechTableState>((set) => ({
  open: false,
  selected: null,
  hosts: 0,
  show: (techId) => set((s) => ({ open: true, selected: techId ?? s.selected })),
  close: () => set({ open: false }),
  host: () => {
    set((s) => ({ hosts: s.hosts + 1, open: false }));
    return () => set((s) => ({ hosts: s.hosts - 1, open: false }));
  },
}));
