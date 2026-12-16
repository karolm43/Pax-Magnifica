import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { overlap } from "./placement";
import { TutorialSpotlight } from "./TutorialSpotlight";

/**
 * The ring is a live picture of the screen: it follows its target when the target moves. Two ways
 * a button moves without the tutorial being told: a layout shift around it (a sibling grew, the
 * hand dock wrote --hand-dock-clear) and an entry animation.
 */
type ObserverCallback = ResizeObserverCallback;

const observers: ObserverCallback[] = [];

class FakeResizeObserver {
  constructor(callback: ObserverCallback) {
    observers.push(callback);
  }
  observe() {}
  unobserve() {}
  disconnect() {}
}

const rect = (top: number, left = 100) =>
  ({
    top,
    left,
    width: 200,
    height: 42,
    right: left + 200,
    bottom: top + 42,
    x: left,
    y: top,
    toJSON: () => ({}),
  }) as DOMRect;

/** The ring of the only target on screen. */
function ringTop(): string {
  const ring = document.querySelector<HTMLElement>('[data-variant="task"]');
  return ring?.style.top ?? "none";
}

describe("TutorialSpotlight follows its target", () => {
  let target: HTMLDivElement;
  let top = 100;

  beforeEach(() => {
    observers.length = 0;
    top = 100;
    vi.stubGlobal("ResizeObserver", FakeResizeObserver);
    target = document.createElement("div");
    target.getBoundingClientRect = () => rect(top);
    document.body.appendChild(target);
  });

  afterEach(() => {
    target.remove();
    vi.unstubAllGlobals();
  });

  it("follows a target moved by a layout change, with no DOM change of its own", async () => {
    render(
      <TutorialSpotlight target={target} variant="task" label="Guide">
        A step
      </TutorialSpotlight>,
    );
    expect(ringTop()).toBe("94px");

    // A sibling grew / the dock wrote its height: the button is 60 px lower, nothing was written
    // into the target's own DOM. The resize observer of the layout reports it.
    top = 160;
    observers.forEach((callback) => callback([], {} as ResizeObserver));
    await waitFor(() => expect(ringTop()).toBe("154px"));
  });

  it("follows a target through an entry animation, frame by frame", async () => {
    render(
      <TutorialSpotlight target={target} variant="task" label="Guide">
        A step
      </TutorialSpotlight>,
    );
    expect(ringTop()).toBe("94px");

    // The window starts sliding in: the animation event starts the short frame-by-frame watch.
    document.dispatchEvent(new Event("animationstart", { bubbles: true }));
    top = 130;
    await waitFor(() => expect(ringTop()).toBe("124px"));
    top = 170;
    await waitFor(() => expect(ringTop()).toBe("164px"));
  });
});

describe("TutorialSpotlight keeps clear of the banner controls", () => {
  const saved: Record<string, PropertyDescriptor | undefined> = {};
  const extra: HTMLElement[] = [];

  const box = (left: number, top: number, width: number, height: number): DOMRect =>
    ({
      left,
      top,
      width,
      height,
      right: left + width,
      bottom: top + height,
      x: left,
      y: top,
      toJSON: () => ({}),
    }) as DOMRect;

  beforeEach(() => {
    // jsdom has no layout: the callout reports the size it would have on screen.
    for (const [name, value] of [
      ["offsetWidth", 340],
      ["offsetHeight", 200],
    ] as const) {
      saved[name] = Object.getOwnPropertyDescriptor(HTMLElement.prototype, name);
      Object.defineProperty(HTMLElement.prototype, name, {
        configurable: true,
        get: () => value,
      });
    }
  });

  afterEach(() => {
    for (const [name, descriptor] of Object.entries(saved)) {
      if (descriptor) Object.defineProperty(HTMLElement.prototype, name, descriptor);
      else delete (HTMLElement.prototype as unknown as Record<string, unknown>)[name];
    }
    extra.splice(0).forEach((node) => node.remove());
  });

  it("moves an existing guide when the mounted More panel becomes visible", async () => {
    const target = document.createElement("div");
    target.getBoundingClientRect = () => box(500, 300, 100, 160);
    const menu = document.createElement("div");
    menu.id = "game-tools";
    menu.hidden = true;
    extra.push(target, menu);
    document.body.append(target, menu);
    render(
      <TutorialSpotlight target={target} variant="task" label="Guide">
        Pick a Strategy Card
      </TutorialSpotlight>,
    );
    const guide = screen.getByRole("dialog", { name: "Guide" });
    const position = () => {
      const [left, top] = [...guide.style.transform.matchAll(/(-?\d+(?:\.\d+)?)px/g)].map(
        (match) => Number(match[1]),
      );
      return box(left, top, 340, 200);
    };
    await waitFor(() => expect(guide.style.transform).toMatch(/^translate\(/));
    const occupied = position();
    menu.getBoundingClientRect = () => occupied;
    menu.hidden = false;
    await waitFor(() => expect(overlap(position(), occupied)).toBe(0));
  });

  it("never covers the strategy-card collapse control", async () => {
    const target = document.createElement("div");
    target.getBoundingClientRect = () => box(500, 300, 100, 160);

    // Real markup shape: the table carries the tutorial target, its banner holds the button.
    const table = document.createElement("div");
    table.setAttribute("data-tutorial-id", "strategy-cards");
    const collapse = document.createElement("button");
    collapse.type = "button";
    collapse.setAttribute("aria-label", "Collapse strategy cards");
    const buttonBox = box(600, 100, 40, 40);
    collapse.getBoundingClientRect = () => buttonBox;
    table.appendChild(collapse);
    extra.push(target, table);
    document.body.append(target, table);

    render(
      <TutorialSpotlight target={target} variant="task" label="Guide">
        <p>Pick a Strategy Card</p>
      </TutorialSpotlight>,
    );

    // Uninterrupted, the callout sits centred right above the cards - over this very button.
    const callout = await waitFor(() => {
      const node = document.querySelector<HTMLElement>("[data-tour-callout]");
      expect(node?.style.transform).toMatch(/^translate\(/);
      return node!;
    });
    const [left, top] = [...callout.style.transform.matchAll(/(-?\d+(?:\.\d+)?)px/g)].map(
      (match) => Number(match[1]),
    );
    expect(overlap({ left, top, width: 340, height: 200 }, buttonBox)).toBe(0);
  });
});
