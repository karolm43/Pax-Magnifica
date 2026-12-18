/**
 * One read of the battle field per salvo. `VolleyLayer` used to ask the DOM for each shooter and
 * victim while it was already starting the recoil animations of the previous bolt - every such
 * read after a style is written forces the whole page to lay out again (T-0052: one layout of
 * 1600 x 900 costs 30-100 ms inside the task that stops the dice of a 25 v 25 roll).
 *
 * Everything is measured once, before the caller writes anything: the field box, both formation
 * zones and every ship. `getBoundingClientRect` of the field is the first read of the commit, so it
 * pays the one layout the roll needs anyway; the ships after it are read against that clean layout.
 * Nothing is read again later, so a volley never lays the page out a second time.
 */
import { clientRectToLayoutRect } from "@/utils/layoutViewport";

export type Placed = {
  /** Centre of the element, px of the field. */
  x: number;
  y: number;
  /** Size of the element, px. */
  w: number;
  h: number;
};

export type FieldMeasure = {
  /** Client size of the field - the smoke canvas is inset: 0 in it. */
  width: number;
  height: number;
  /** By side ("left" / "right"). */
  bySide: Map<string, HTMLElement[]>;
  /** By side and base type: `left|cruiser`. */
  byBase: Map<string, HTMLElement[]>;
  /** The formation zone of a side. */
  zones: Map<string, HTMLElement>;
  /** Centre and size of every ship and of both zones. */
  placed: Map<Element, Placed>;
};

const SHIP = "[data-ship-side]";
const ZONE = "[data-formation]";

function push(map: Map<string, HTMLElement[]>, key: string, el: HTMLElement) {
  const list = map.get(key);
  if (list) list.push(el);
  else map.set(key, [el]);
}

/** The one DOM read of a salvo. */
export function measureField(field: HTMLElement): FieldMeasure {
  // Layout px (T-0703): rects are client px, but `placed` positions elements in
  // the field and sits next to `clientWidth/Height` (layout) below.
  const box = clientRectToLayoutRect(field.getBoundingClientRect());
  const ships = [...field.querySelectorAll<HTMLElement>(SHIP)];
  const zones = [...field.querySelectorAll<HTMLElement>(ZONE)];
  const bySide = new Map<string, HTMLElement[]>();
  const byBase = new Map<string, HTMLElement[]>();
  const zonesOf = new Map<string, HTMLElement>();
  const placed = new Map<Element, Placed>();
  // Ships and zones together: one rect each, all before the caller writes a single style.
  for (const el of [...ships, ...zones]) {
    const r = clientRectToLayoutRect(el.getBoundingClientRect());
    placed.set(el, {
      x: r.left - box.left + r.width / 2,
      y: r.top - box.top + r.height / 2,
      w: r.width,
      h: r.height,
    });
  }
  for (const el of ships) {
    const side = el.dataset.shipSide ?? "";
    push(bySide, side, el);
    push(byBase, `${side}|${el.dataset.shipBase ?? ""}`, el);
  }
  for (const el of zones) zonesOf.set(el.dataset.formation ?? "", el);
  // The layout is clean after the reads above, so these two cost nothing.
  return {
    width: field.clientWidth,
    height: field.clientHeight,
    bySide,
    byBase,
    zones: zonesOf,
    placed,
  };
}
