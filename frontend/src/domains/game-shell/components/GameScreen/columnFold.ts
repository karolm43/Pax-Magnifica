import { useRef } from "react";
import { create } from "zustand";
import { loadStoredChoice, saveStoredChoice } from "@/utils/localStorageSettings";

/** The two side columns the player can fold away to the edge of the screen (T-0867). */
export type FoldColumn = "seats" | "log";

const key = (column: FoldColumn) => `ti4_fold_${column}`;
const stored = (column: FoldColumn) => loadStoredChoice(key(column), ["true", "false"]) === "true";

const useFoldStore = create<Record<FoldColumn, boolean>>(() => ({ seats: stored("seats"), log: stored("log") }));

/** Whether a column is folded, and the switch; the choice survives a reload. */
export function useColumnFold(column: FoldColumn): [folded: boolean, toggle: () => void] {
  const folded = useFoldStore((s) => s[column]);
  const toggle = () => {
    useFoldStore.setState({ [column]: !folded });
    saveStoredChoice(key(column), String(!folded), `${column} column fold`);
  };
  return [folded, toggle];
}

/** The two switches of a folding panel, on the panel and on its edge tab: the focus goes from one to the other. */
export function useFoldFocus(folded: boolean, toggle: () => void) {
  const fold = useRef<HTMLButtonElement>(null);
  const tab = useRef<HTMLButtonElement>(null);
  const flip = () => {
    const next = folded ? fold : tab;
    toggle();
    requestAnimationFrame(() => next.current?.focus({ preventScroll: true }));
  };
  return { fold, tab, flip };
}
