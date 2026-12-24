import { useEffect } from "react";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import {
  clientRectToLayoutRect,
  clientToLayoutPx,
  layoutViewportSize,
} from "@/utils/layoutViewport";
import { activityRailWidth, mapBand } from "@/state/activityRail";
import type { SearchKey } from "./searchKeys";

const MATCH_ATTR = "data-search-match";
const CURRENT_ATTR = "data-search-current";

function isMapHit(element: HTMLElement) {
  return element.dataset.searchScope?.startsWith("map") ?? false;
}

/** Board hits in reading order, so stepping through a category sweeps the map. */
function byReadingOrder(a: HTMLElement, b: HTMLElement) {
  const ra = a.getBoundingClientRect();
  const rb = b.getBoundingClientRect();
  return ra.top - rb.top || ra.left - rb.left;
}

/**
 * Every rendered element tagged with one of these keys: the board first, top
 * to bottom, then the player areas in page order. Elements with no box (a
 * collapsed sidebar, a hidden breakpoint variant) are skipped, since there is
 * nothing to show.
 */
export function findSearchHits(
  targets: SearchKey[],
  boardOnly = false,
): HTMLElement[] {
  if (targets.length === 0) return [];
  const scope = boardOnly ? "[data-search-scope]" : "";
  const selector = targets
    .map((key) => `[data-search-key="${CSS.escape(key)}"]${scope}`)
    .join(",");
  const hits = Array.from(document.querySelectorAll<HTMLElement>(selector)).filter(
    (element) => element.getClientRects().length > 0,
  );
  // The whole table's technologies cover the page: while they are open, only what stands in them can be seen.
  const inTable = hits.filter((element) => element.closest("[data-tech-table]"));
  if (inTable.length > 0) return inTable;
  return [
    ...hits.filter(isMapHit).sort(byReadingOrder),
    ...hits.filter((hit) => !isMapHit(hit)),
  ];
}

function markHits(targets: SearchKey[], boardOnly: boolean) {
  findSearchHits(targets, boardOnly).forEach((hit) => hit.setAttribute(MATCH_ATTR, ""));
}

function clearMarks(attribute: string) {
  document
    .querySelectorAll(`[${attribute}]`)
    .forEach((element) => element.removeAttribute(attribute));
}

/** Past this share of the viewport a target is aligned by its start edge, not centred. */
const OVERSIZED_SHARE = 0.6;

/**
 * Centres a map hit in the visible map band left of the Activity glass, so a
 * planet or system jump never lands under the rail (T-0720). Returns false when
 * the hit has no measured map scroller (embedded maps, jsdom), so the caller
 * falls back to `scrollIntoView`.
 */
function scrollMapHitIntoBand(hit: HTMLElement, behavior: ScrollBehavior): boolean {
  const scroller = hit.closest<HTMLElement>("[data-table-scroller]");
  if (!scroller) return false;
  const scrollerRect = scroller.getBoundingClientRect();
  const hitRect = hit.getBoundingClientRect();
  if (!(scrollerRect.width > 0 && scrollerRect.height > 0)) return false;

  // Layout px (T-0703): rect diffs are converted together with the scroller size.
  const viewportWidth = clientToLayoutPx(scrollerRect.width);
  const viewportHeight = clientToLayoutPx(scrollerRect.height);
  const band = mapBand(viewportWidth, activityRailWidth());
  const hitLeft = clientToLayoutPx(hitRect.left - scrollerRect.left);
  const hitTop = clientToLayoutPx(hitRect.top - scrollerRect.top);
  const hitWidth = clientToLayoutPx(hitRect.width);
  const hitHeight = clientToLayoutPx(hitRect.height);
  const left =
    hitWidth > band.width * OVERSIZED_SHARE
      ? scroller.scrollLeft + hitLeft
      : scroller.scrollLeft + hitLeft + hitWidth / 2 - band.centre;
  const top =
    hitHeight > viewportHeight * OVERSIZED_SHARE
      ? scroller.scrollTop + hitTop
      : scroller.scrollTop + hitTop + hitHeight / 2 - viewportHeight / 2;
  scroller.scrollTo({ left: Math.max(0, left), top: Math.max(0, top), behavior });
  return true;
}

/**
 * Moves the "you are here" mark to one hit and brings it into view. A target
 * wider or taller than most of the viewport (a whole player card) is aligned by
 * its leading edge, since centring it would push its header off screen.
 */
export function focusSearchHit(hit: HTMLElement) {
  clearMarks(CURRENT_ATTR);
  hit.setAttribute(CURRENT_ATTR, "");

  // Layout px (T-0703): rect and viewport converted together (ratio unchanged).
  const rect = clientRectToLayoutRect(hit.getBoundingClientRect());
  const viewport = layoutViewportSize();
  const behavior: ScrollBehavior = prefersReducedMotion() ? "auto" : "smooth";
  if (isMapHit(hit) && scrollMapHitIntoBand(hit, behavior)) return;
  hit.scrollIntoView({
    behavior,
    block: rect.height > viewport.height * OVERSIZED_SHARE ? "start" : "center",
    inline: rect.width > viewport.width * OVERSIZED_SHARE ? "start" : "center",
  });
}

/** Jak długo zostaje podświetlenie celu skoku (skróty, klik w kartę planety). */
const JUMP_FLASH_MS = 1600;
let jumpFlashTimer = 0;

/**
 * Skok poza wyszukiwarką: przewija do elementu i na chwilę podświetla go stylem
 * bieżącego trafienia, potem znacznik sam znika.
 */
export function jumpToSearchHit(hit: HTMLElement) {
  focusSearchHit(hit);
  flashSearchHit(hit);
}

/** The same short highlight without the scrolling (the caller moves the view itself). */
export function flashSearchHit(hit: HTMLElement) {
  clearMarks(CURRENT_ATTR);
  hit.setAttribute(CURRENT_ATTR, "");
  window.clearTimeout(jumpFlashTimer);
  jumpFlashTimer = window.setTimeout(
    () => hit.removeAttribute(CURRENT_ATTR),
    JUMP_FLASH_MS,
  );
}

/**
 * Marks every element matching the active result's targets. The marks are attributes set
 * outside React so the hundreds of tagged cards never subscribe to search state;
 * a mutation observer re-applies them when the board re-renders new nodes, for
 * instance after a live game update or a tab switch.
 */
export function useSearchHighlight(
  targets: SearchKey[] | null,
  boardOnly = false,
) {
  /* A string dependency, so a rebuilt but identical target list doesn't re-mark. */
  const targetList = targets?.join("|") ?? "";

  useEffect(() => {
    if (!targetList) return;
    const activeTargets = targetList.split("|") as SearchKey[];

    markHits(activeTargets, boardOnly);

    let frame = 0;
    const observer = new MutationObserver(() => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => markHits(activeTargets, boardOnly));
    });
    observer.observe(document.body, { childList: true, subtree: true });

    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
      clearMarks(MATCH_ATTR);
      clearMarks(CURRENT_ATTR);
    };
  }, [targetList, boardOnly]);
}
