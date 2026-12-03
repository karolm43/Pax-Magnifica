import { create } from "zustand";
import type { MultiSelection } from "./components/UnitStack/selectionCapacity";

/** Units being dragged: the map needs to know where they came from (``heldStore`` does not). */
export type UnitHand = {
  selection: MultiSelection;
  /** More units of the source system can join by right click / Ctrl. */
  canTakeMore: boolean;
  /** Half the height of the sprites in the hand (screen px) - the HUD stays clear of them. */
  reach: number;
};

type UnitHandStore = {
  hand: UnitHand | null;
  setHand: (hand: UnitHand | null) => void;
  /** Why the last unit could not be taken along; shown at the pointer for a moment. */
  refusal: string | null;
  refuse: (reason: string) => void;
};

const REFUSAL_MS = 1800;
let refusalTimer: ReturnType<typeof setTimeout> | undefined;

export const useUnitHand = create<UnitHandStore>((set) => ({
  hand: null,
  setHand: (hand) => {
    clearTimeout(refusalTimer);
    set({ hand, refusal: null });
  },
  refusal: null,
  refuse: (reason) => {
    clearTimeout(refusalTimer);
    set({ refusal: reason });
    refusalTimer = setTimeout(() => set({ refusal: null }), REFUSAL_MS);
  },
}));
