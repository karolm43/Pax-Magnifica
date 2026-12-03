import { create } from "zustand";

/**
 * Where the Decisions panel lives while the battle window is open: the window covers the whole
 * screen with a fleet on each side, so a floating panel always hid one of them. The centre column
 * offers a place (`node`) and names the decisions it already shows itself (`handled`: the "pick a
 * unit" notes), so no choice is on the screen twice. Anything else stays visible, inside the column.
 */
type BattleDecisionSlot = {
  node: HTMLElement | null;
  handled: readonly string[];
  setNode: (node: HTMLElement | null) => void;
  setHandled: (offerIds: readonly string[]) => void;
};

const NONE: readonly string[] = [];

export const useBattleDecisionSlot = create<BattleDecisionSlot>((set) => ({
  node: null,
  handled: NONE,
  setNode: (node) => set(node ? { node } : { node: null, handled: NONE }),
  setHandled: (offerIds) =>
    set((s) => (s.handled.join() === offerIds.join() ? s : { handled: offerIds })),
}));
