import { describe, expect, it, vi } from "vitest";
import { measureField } from "./volleyField";

type Rect = { left: number; top: number; width: number; height: number };

/** A ship element of the battle field with a fixed rect (jsdom has no layout). */
function ship(field: HTMLElement, side: "left" | "right", base: string, rect: Rect) {
  const el = document.createElement("div");
  el.dataset.shipSide = side;
  el.dataset.shipBase = base;
  el.dataset.base = base;
  el.getBoundingClientRect = () => rect as DOMRect;
  field.append(el);
  return el;
}

function zone(field: HTMLElement, side: "left" | "right", rect: Rect) {
  const el = document.createElement("div");
  el.dataset.formation = side;
  el.getBoundingClientRect = () => rect as DOMRect;
  field.append(el);
  return el;
}

function fieldWith(rect: Rect, client = { width: 1600, height: 820 }) {
  const field = document.createElement("div");
  field.getBoundingClientRect = () => rect as DOMRect;
  Object.defineProperty(field, "clientWidth", { value: client.width });
  Object.defineProperty(field, "clientHeight", { value: client.height });
  document.body.append(field);
  return field;
}

describe("measureField", () => {
  it("reads the field, every ship and both zones exactly once", () => {
    const field = fieldWith({ left: 0, top: 0, width: 1600, height: 820 });
    const reads: string[] = [];
    const count = (el: HTMLElement, label: string) => {
      el.getBoundingClientRect = () => {
        reads.push(label);
        return { left: 100, top: 200, width: 80, height: 40 } as DOMRect;
      };
      return el;
    };
    count(field, "field");
    for (let i = 0; i < 25; i += 1) {
      count(ship(field, "left", "cruiser", { left: 0, top: 0, width: 1, height: 1 }), `left${i}`);
    }
    for (let i = 0; i < 25; i += 1) {
      count(ship(field, "right", "cruiser", { left: 0, top: 0, width: 1, height: 1 }), `right${i}`);
    }
    count(zone(field, "left", { left: 0, top: 0, width: 1, height: 1 }), "zone-left");
    count(zone(field, "right", { left: 0, top: 0, width: 1, height: 1 }), "zone-right");

    const m = measureField(field);

    // One read per element, no element read twice - the whole point of the snapshot.
    expect(reads.filter((r) => r === "field")).toHaveLength(1);
    expect(reads).toHaveLength(53);
    expect(new Set(reads).size).toBe(53);
    expect(m.bySide.get("left")).toHaveLength(25);
    expect(m.bySide.get("right")).toHaveLength(25);
    expect(m.byBase.get("left|cruiser")).toHaveLength(25);
    expect(m.zones.get("left")).toBeTruthy();
    expect(m.width).toBe(1600);
    expect(m.height).toBe(820);
  });

  it("keeps the centre relative to the field and does not read the DOM again", () => {
    const field = fieldWith({ left: 40, top: 60, width: 1600, height: 820 });
    const shooter = ship(field, "left", "cruiser", { left: 140, top: 260, width: 80, height: 40 });
    const target = ship(field, "right", "fighter", { left: 1000, top: 400, width: 30, height: 30 });
    const zoneEl = zone(field, "left", { left: 40, top: 60, width: 576, height: 551 });

    const m = measureField(field);
    const reads = vi.fn();
    for (const el of [shooter, target]) el.getBoundingClientRect = reads;

    expect(m.placed.get(shooter)).toEqual({ x: 140, y: 220, w: 80, h: 40 });
    expect(m.placed.get(target)).toEqual({ x: 975, y: 355, w: 30, h: 30 });
    expect(m.placed.get(zoneEl)).toEqual({ x: 288, y: 275.5, w: 576, h: 551 });
    expect(m.byBase.get("right|fighter")).toEqual([target]);
    expect(m.zones.get("left")).toBe(zoneEl);
    expect(reads).not.toHaveBeenCalled();
  });
});
