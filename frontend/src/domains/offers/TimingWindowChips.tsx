import { useEffect, useMemo, useRef, useState } from "react";
import { goneSince, mergeGone, type Gone } from "./timingWindows";

/**
 * Elementy, które zniknęły z `items`, trzymane przez `CLOSED_NOTICE_MS`. `items` musi mieć stałą
 * referencję między renderami (useMemo), a `key` być funkcją modułu.
 */
export function useRecentlyGone<T>(items: T[], key: (item: T) => string): T[] {
  const prev = useRef<T[]>(items);
  const [gone, setGone] = useState<Gone<T>[]>([]);
  useEffect(() => {
    const just = goneSince(prev.current, items, key);
    prev.current = items;
    setGone((cur) => mergeGone(cur, just, items, key, Date.now()));
  }, [items, key]);
  // Jeden zegar do najbliższego wygaśnięcia (nie ginie przy kolejnej zmianie listy).
  useEffect(() => {
    if (gone.length === 0) return;
    const next = Math.min(...gone.map((g) => g.until));
    const timer = window.setTimeout(
      () => setGone((cur) => mergeGone(cur, [], [], key, Date.now())),
      Math.max(0, next - Date.now()) + 20,
    );
    return () => window.clearTimeout(timer);
  }, [gone, key]);
  return useMemo(() => gone.map((g) => g.item), [gone]);
}

