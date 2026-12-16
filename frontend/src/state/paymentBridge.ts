import { useEffect, useRef } from "react";
import { create } from "zustand";

/** `dataTransfer` type of a planet dragged from the hand dock into an open payment (T-0589). */
export const PLANET_DRAG_TYPE = "text/x-planet";

/** What a payment window contributes to the hand dock while it is open. */
export type PaymentBridgeInput = {
  /** Planet ids the window lets the player spend right now. */
  pickable: string[];
  /** Planet ids already picked in this payment. */
  picked: string[];
  /** Toggles one planet in the window's payment (same handler the window's own tiles use). */
  toggle: (planetId: string) => void;
};

/** One registered payment window; the top of the stack owns the hand dock. */
export type PaymentBridgeEntry = PaymentBridgeInput & { id: number };

type PaymentBridgeState = {
  stack: PaymentBridgeEntry[];
  push: (entry: PaymentBridgeEntry) => void;
  update: (id: number, patch: Pick<PaymentBridgeInput, "pickable" | "picked">) => void;
  remove: (id: number) => void;
  clear: () => void;
};

const NO_IDS: string[] = [];

const sameIds = (a: string[], b: string[]) =>
  a.length === b.length && a.every((value, index) => value === b[index]);

/**
 * Payment windows are controlled locally, so they register here while mounted. The last
 * mounted window is on top and owns the hand dock's planet picks.
 */
export const usePaymentBridgeStore = create<PaymentBridgeState>((set) => ({
  stack: [],
  push: (entry) => set((state) => ({ stack: [...state.stack, entry] })),
  update: (id, patch) =>
    set((state) => {
      const index = state.stack.findIndex((entry) => entry.id === id);
      if (index < 0) return state;
      const current = state.stack[index];
      if (sameIds(current.pickable, patch.pickable) && sameIds(current.picked, patch.picked)) {
        return state;
      }
      const stack = state.stack.slice();
      stack[index] = { ...current, pickable: patch.pickable, picked: patch.picked };
      return { stack };
    }),
  remove: (id) =>
    set((state) => {
      const stack = state.stack.filter((entry) => entry.id !== id);
      return stack.length === state.stack.length ? state : { stack };
    }),
  clear: () => set({ stack: [] }),
}));

export const selectTopPayment = (state: PaymentBridgeState): PaymentBridgeEntry | null =>
  state.stack[state.stack.length - 1] ?? null;

export const selectTopPickable = (state: PaymentBridgeState): string[] =>
  selectTopPayment(state)?.pickable ?? NO_IDS;

export const selectTopPicked = (state: PaymentBridgeState): string[] =>
  selectTopPayment(state)?.picked ?? NO_IDS;

export const selectTopToggle = (
  state: PaymentBridgeState,
): ((planetId: string) => void) | null => selectTopPayment(state)?.toggle ?? null;

/** The payment window currently owning the hand dock, or null outside a payment. */
export function useTopPayment(): PaymentBridgeEntry | null {
  return usePaymentBridgeStore(selectTopPayment);
}

let nextId = 1;

/**
 * Registers a payment window's pick state for as long as `entry` is non-null and the calling
 * component is mounted. Updates the same stack entry in place when the picks change, so a
 * re-render never reorders windows; the stored toggle always calls the latest handler.
 */
export function usePaymentBridge(entry: PaymentBridgeInput | null): void {
  const active = entry !== null;
  const entryRef = useRef(entry);
  entryRef.current = entry;
  const toggleRef = useRef(entry?.toggle);
  toggleRef.current = entry?.toggle;
  const idRef = useRef<number | null>(null);
  const pickableKey = entry?.pickable.join("\u0000") ?? "";
  const pickedKey = entry?.picked.join("\u0000") ?? "";

  useEffect(() => {
    if (!active) return;
    const current = entryRef.current;
    if (!current) return;
    const id = nextId++;
    idRef.current = id;
    usePaymentBridgeStore.getState().push({
      id,
      pickable: current.pickable,
      picked: current.picked,
      toggle: (planetId) => toggleRef.current?.(planetId),
    });
    return () => {
      idRef.current = null;
      usePaymentBridgeStore.getState().remove(id);
    };
  }, [active]);

  useEffect(() => {
    const id = idRef.current;
    if (!active || id === null) return;
    const current = entryRef.current;
    if (!current) return;
    usePaymentBridgeStore.getState().update(id, {
      pickable: current.pickable,
      picked: current.picked,
    });
  }, [active, pickableKey, pickedKey]);
}
