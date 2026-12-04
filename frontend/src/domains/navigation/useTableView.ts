import { useEffect, useState, type RefObject } from "react";
import { setTableView, useTableNav, type TableView } from "./tableNav";

/** The deck under the board counts as "in view" from this share of the viewport's height up. */
const BOARD_SHARE = 0.35;

/** Whether the map scroller shows the board or the areas under it. */
export function useTableView(): TableView {
  return useTableNav((s) => s.view);
}

/**
 * Keeps `useTableView` true for one scroller. Two observed elements and no scroll handler: the
 * areas are in view when the deck's upper edge has passed the top third of the viewport, and never
 * while the scroller stands at its very top (a small board on a tall screen).
 */
export function useTableViewObserver(
  scroller: RefObject<HTMLElement | null>,
  top: RefObject<HTMLElement | null>,
  deck: RefObject<HTMLElement | null>,
  enabled: boolean,
) {
  useEffect(() => {
    const root = scroller.current;
    if (!enabled || !root || !top.current || !deck.current) return;
    if (typeof IntersectionObserver === "undefined") return;
    let atTop = true;
    let deckHigh = false;
    const read = () => {
      // A hidden tab has no size and says nothing about where the player is.
      if (root.clientHeight > 0) setTableView(deckHigh && !atTop ? "areas" : "board");
    };
    const topObserver = new IntersectionObserver(
      (entries) => {
        atTop = entries[entries.length - 1].isIntersecting;
        read();
      },
      { root },
    );
    const deckObserver = new IntersectionObserver(
      (entries) => {
        deckHigh = entries[entries.length - 1].isIntersecting;
        read();
      },
      { root, rootMargin: `0px 0px -${(1 - BOARD_SHARE) * 100}% 0px` },
    );
    topObserver.observe(top.current);
    deckObserver.observe(deck.current);
    return () => {
      topObserver.disconnect();
      deckObserver.disconnect();
      setTableView("board");
    };
  }, [scroller, top, deck, enabled]);
}

/**
 * A floating panel steps aside in the areas view: it is folded to its tab (`FoldTab`) until the
 * player opens it there, and back on the board it is where and how it was.
 */
export function useStepAside(): { aside: boolean; folded: boolean; toggle: () => void } {
  const aside = useTableView() === "areas";
  const [peek, setPeek] = useState(false);
  useEffect(() => {
    if (!aside) setPeek(false);
  }, [aside]);
  return { aside, folded: aside && !peek, toggle: () => setPeek((open) => !open) };
}
