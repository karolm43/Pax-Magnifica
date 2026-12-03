import { create } from "zustand";

/** One kind of piece lying in a player's hand (``id`` of a unit = its async id, e.g. ``cv``). */
export type HeldPiece =
  | { kind: "unit"; id: string; count: number }
  | { kind: "token"; id: "tactic"; count: 1 };

type HeldStore = {
  /** Owner of the pieces (faction id); null = the hand is empty. */
  faction: string | null;
  pieces: HeldPiece[];
  setHeld: (faction: string, pieces: HeldPiece[]) => void;
  clearHeld: () => void;
};

/** The one source of "what is in my hand right now". Presentation only, never game state. */
export const useHeldStore = create<HeldStore>((set) => ({
  faction: null,
  pieces: [],
  setHeld: (faction, pieces) => set({ faction, pieces }),
  clearHeld: () => set((s) => (s.faction === null ? s : { faction: null, pieces: [] })),
}));
