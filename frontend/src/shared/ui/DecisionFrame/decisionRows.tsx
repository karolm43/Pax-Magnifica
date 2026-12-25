import {
  createContext,
  useCallback,
  useContext,
  useId,
  useLayoutEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

/*
 * The Decisions panel shows one decision open and the others as one-line rows
 * (`docs/plans/notices-and-decisions.md` section 2). The frames come from several components, so
 * each one reports itself here and reads whether it is the open one.
 */

/** Order of the rows: reactions (0), then mandatory decisions, trade offers, offers one may decline, the rest. */
export const MANDATORY_RANK = 1;
export const TRADE_RANK = 2;
export const OFFER_RANK = 3;
export const OPTIONAL_RANK = 4;

type Row = { id: string; rank: number; pinned: boolean };

type Rows = {
  rows: readonly Row[];
  /** The row the player opened; null = they folded the open one; undefined = the first in order. */
  chosen: string | null | undefined;
  autoOpen: boolean;
  report: (row: Row) => () => void;
  choose: (id: string | null) => void;
};

const RowsContext = createContext<Rows | null>(null);
const RankContext = createContext(0);

/** Frames inside share one accordion. `autoOpen = false`: every row waits folded for a click. */
export function DecisionRows({ autoOpen = true, children }: { autoOpen?: boolean; children: ReactNode }) {
  const [state, setState] = useState<{ rows: readonly Row[]; chosen: string | null | undefined }>({
    rows: [],
    chosen: undefined,
  });
  const report = useCallback((row: Row) => {
    setState((s) => {
      const open = s.rows.find((r) => r.id === s.chosen);
      // A reaction, or something more urgent than the player's own choice, takes the open place.
      const urgent = row.pinned || (open !== undefined && row.rank < open.rank);
      return { rows: [...s.rows, row], chosen: urgent ? undefined : s.chosen };
    });
    return () => setState((s) => ({ ...s, rows: s.rows.filter((r) => r.id !== row.id) }));
  }, []);
  const choose = useCallback((id: string | null) => setState((s) => ({ ...s, chosen: id })), []);
  const value = useMemo(() => ({ ...state, autoOpen, report, choose }), [state, autoOpen, report, choose]);
  return <RowsContext.Provider value={value}>{children}</RowsContext.Provider>;
}

/** Place of the frames inside in the order of decisions: the lowest rank opens first (0 = a reaction). */
export function DecisionRank({ value, children }: { value: number; children: ReactNode }) {
  return <RankContext.Provider value={value}>{children}</RankContext.Provider>;
}

function openRow({ rows, chosen, autoOpen }: Rows): string | null {
  if (chosen === null) return null;
  if (chosen !== undefined && rows.some((r) => r.id === chosen)) return chosen;
  if (!autoOpen) return null;
  return rows.reduce<Row | null>((best, r) => (best && best.rank <= r.rank ? best : r), null)?.id ?? null;
}

/**
 * This frame's place in the panel, or null outside one (`enabled = false`: a frame inside another
 * window). A `pinned` frame - a timed reaction - is always open.
 */
export function useDecisionRow(
  enabled: boolean,
  pinned: boolean,
): { open: boolean; setOpen: (open: boolean) => void; awaited: boolean } | null {
  const context = useContext(RowsContext);
  const rank = useContext(RankContext);
  const id = useId();
  const report = enabled ? context?.report : undefined;
  // Layout effect: the right row is open before the first paint.
  useLayoutEffect(() => report?.({ id, rank, pinned }), [report, id, rank, pinned]);
  if (!context || !enabled) return null;
  return {
    open: pinned || openRow(context) === id,
    setOpen: (open) => context.choose(open ? id : null),
    // The game stands still until this one is answered: only then its main button is the next step (gold).
    awaited: rank !== TRADE_RANK && rank !== OPTIONAL_RANK,
  };
}
