import { create } from "zustand";
import {
  findSearchHits,
  flashSearchHit,
  jumpToSearchHit,
} from "@/domains/search/searchHits";
import { searchKey } from "@/domains/search/searchKeys";
import { prefersReducedMotion } from "@/shared/motion/motionPolicy";
import { clientToLayoutPx } from "@/utils/layoutViewport";

/**
 * Moving the eyes around the table: map <-> a player's area under it <-> the objectives. The keys
 * (`useKeyboardShortcuts`), the stat hexes, the turn order and the seat bar all call this module,
 * so every way there remembers the same place and the same way back.
 */

/** The map's scroller: the board on top, the objectives and the player areas under it. */
export const TABLE_SCROLLER_ATTR = "data-table-scroller";
/** The sideways scroller of the player areas (they are wider than the screen). */
export const AREAS_SCROLLER_ATTR = "data-areas-scroller";
/** The objectives and points under the board. */
export const JUMP_OBJECTIVES_ATTR = "data-jump-objectives";
/** Room kept above a target: the seat bar (`SeatBar.module.css`) and a small gap. */
export const SEAT_BAR_HEIGHT = 54;
const TARGET_GAP = 8;

/** What the map scroller shows: the board, or what lies under it. */
export type TableView = "board" | "areas";
/** Where the last jump went: a faction's player area or the objectives. */
export type TableSpot = { area: string } | { objectives: true };

type TableNavState = {
  view: TableView;
  spot: TableSpot | null;
  /** Where on the board the player was before the jump. */
  boardPlace: { left: number; top: number } | null;
};

export const useTableNav = create<TableNavState>(() => ({
  view: "board",
  spot: null,
  boardPlace: null,
}));

const behavior = (): ScrollBehavior => (prefersReducedMotion() ? "auto" : "smooth");

const scroller = () => document.querySelector<HTMLElement>(`[${TABLE_SCROLLER_ATTR}]`);

/** Called by `useTableViewObserver`; scrolling back to the board by hand ends the visit. */
export function setTableView(view: TableView) {
  const before = useTableNav.getState().view;
  if (before === view) return;
  useTableNav.setState(
    view === "board" ? { view, spot: null, boardPlace: null } : { view },
  );
}

/** The faction the last jump went to, for "the same key again" and the mark on the seat bar. */
export const currentArea = (spot: TableSpot | null): string | null =>
  spot && "area" in spot ? spot.area : null;

function goTo(target: HTMLElement, spot: TableSpot) {
  const room = scroller();
  if (!room) return;
  const { view, spot: from } = useTableNav.getState();
  if (view === "board" && from === null) {
    useTableNav.setState({ boardPlace: { left: room.scrollLeft, top: room.scrollTop } });
  }
  useTableNav.setState({ spot });
  // Layout px (T-0703): the rect diff is client px, scrollTop is layout px.
  const top =
    room.scrollTop +
    clientToLayoutPx(
      target.getBoundingClientRect().top - room.getBoundingClientRect().top,
    ) -
    SEAT_BAR_HEIGHT -
    TARGET_GAP;
  room.scrollTo({ top: Math.max(0, top), behavior: behavior() });
  // The left edge of the row (name, leaders) is always the first thing to see.
  target
    .closest<HTMLElement>(`[${AREAS_SCROLLER_ATTR}]`)
    ?.scrollTo({ left: 0, behavior: behavior() });
}

/** To the map, to the same place it was left at. */
export function backToMap() {
  const { spot, view, boardPlace } = useTableNav.getState();
  const place = spot !== null || view === "areas" ? boardPlace : null;
  useTableNav.setState({ spot: null });
  scroller()?.scrollTo({ top: 0, ...place, behavior: behavior() });
}

/** To a player's area under the board; a second call for the same player goes back to the map. */
export function jumpToArea(faction: string) {
  if (currentArea(useTableNav.getState().spot) === faction) {
    backToMap();
    return;
  }
  const row = findSearchHits([searchKey("faction", faction)]).find(
    (hit) => !hit.dataset.searchScope && hit.closest(`[${TABLE_SCROLLER_ATTR}]`),
  );
  if (!row) return;
  goTo(row, { area: faction });
  flashSearchHit(row);
}

/** To the player's field next to the board. */
export function jumpToSeatOnBoard(faction: string) {
  const hex = findSearchHits([searchKey("faction", faction)]).find((hit) =>
    hit.dataset.searchScope?.startsWith("map"),
  );
  if (!hex) return;
  useTableNav.setState({ spot: null, boardPlace: null });
  jumpToSearchHit(hex);
}

/** To the objectives and points; a second call goes back to the map. */
export function jumpToObjectives() {
  const { spot } = useTableNav.getState();
  if (spot && "objectives" in spot) {
    backToMap();
    return;
  }
  const section = document.querySelector<HTMLElement>(`[${JUMP_OBJECTIVES_ATTR}]`);
  if (section) goTo(section, { objectives: true });
}

/** One area further (or back) along the seats, around the table. */
export function stepArea(factions: string[], delta: 1 | -1) {
  if (factions.length === 0) return;
  const at = factions.indexOf(currentArea(useTableNav.getState().spot) ?? "");
  const from = at >= 0 ? at : delta > 0 ? -1 : 0;
  const next = factions[(from + delta + factions.length) % factions.length];
  if (currentArea(useTableNav.getState().spot) !== next) jumpToArea(next);
}
