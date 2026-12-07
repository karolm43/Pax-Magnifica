/**
 * /dev/units/wall (T-0171) as the user uses it: every preview of `/dev/units` is a row, a row is
 * mounted only while it intersects the viewport, each mounted row replays itself on a loop, and
 * the phase/text filters narrow the list. The battle previews are replaced by probes (as in
 * `DevUnitHardwarePage.test.tsx`) so the assertions see the row bookkeeping, not the animation.
 */
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UNIT_VIEWS } from "./DevUnitHardwarePage";
import {
  DevUnitWallPage,
  ENTRY_LOOP_MS,
  PREVIEW_GAP,
  PREVIEW_HEIGHT,
  PREVIEW_HEIGHT_PX,
  PREVIEW_WIDTH,
  SALVO_LOOP_MS,
  wallColumnWidth,
  wallRows,
  wallRowLabel,
  wallScale,
} from "./DevUnitWallPage";

vi.mock("@/domains/battle/BattleFleet", () => ({
  BattleFleet: ({ entryKey, align }: { entryKey: string; align: string }) => (
    <div data-fleet={entryKey} data-align={align} />
  ),
}));

vi.mock("@/domains/battle/BattleVolley", () => ({
  BATTLE_BACKGROUND: { space: "", ground: "" },
  VolleyLayer: () => <div data-volley />,
}));

type ObserverCallback = IntersectionObserverCallback;

/** A controllable `IntersectionObserver`: a test decides which rows intersect. */
class MockObserver {
  static all: MockObserver[] = [];
  readonly targets = new Set<Element>();
  constructor(private readonly callback: ObserverCallback) {
    MockObserver.all.push(this);
  }
  observe(target: Element) {
    this.targets.add(target);
  }
  unobserve(target: Element) {
    this.targets.delete(target);
  }
  disconnect() {
    this.targets.clear();
  }
  takeRecords(): IntersectionObserverEntry[] {
    return [];
  }
  /** The test's hand on the observer: these targets enter or leave the viewport. */
  set(isIntersecting: boolean, targets: Element[]) {
    this.callback(
      targets.map((target) => ({ isIntersecting, target }) as IntersectionObserverEntry),
      this as unknown as IntersectionObserver,
    );
  }
}

/** A controllable `ResizeObserver`: a test reports the width/height it would have measured. */
class MockResizeObserver {
  static all: MockResizeObserver[] = [];
  readonly targets = new Set<Element>();
  constructor(private readonly callback: ResizeObserverCallback) {
    MockResizeObserver.all.push(this);
  }
  observe(target: Element) {
    this.targets.add(target);
  }
  unobserve(target: Element) {
    this.targets.delete(target);
  }
  disconnect() {
    this.targets.clear();
  }
  fire(target: Element, width: number, height: number) {
    this.callback(
      [
        {
          target,
          contentRect: { x: 0, y: 0, top: 0, left: 0, width, height, right: width, bottom: height },
        } as unknown as ResizeObserverEntry,
      ],
      this as unknown as ResizeObserver,
    );
  }
}

/** Report the box a browser would have measured for `target` (row width, or a preview's canvas). */
function resize(target: Element, width: number, height: number) {
  const observer = MockResizeObserver.all.find((candidate) => candidate.targets.has(target));
  if (!observer) throw new Error("no resize observer for that element");
  act(() => observer.fire(target, width, height));
}

beforeEach(() => {
  MockObserver.all = [];
  MockResizeObserver.all = [];
  vi.stubGlobal("IntersectionObserver", MockObserver as unknown as typeof IntersectionObserver);
  vi.stubGlobal("ResizeObserver", MockResizeObserver as unknown as typeof ResizeObserver);
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

const renderWall = () =>
  render(
    <MemoryRouter initialEntries={["/dev/units/wall"]}>
      <DevUnitWallPage />
    </MemoryRouter>,
  );

const rowElement = (key: string) => {
  const element = document.querySelector(`[data-wall-row="${key}"]`);
  if (!(element instanceof HTMLElement)) throw new Error(`no row ${key}`);
  return element;
};

/** Scroll one row into the viewport (the observer of that exact element fires). */
function enter(key: string) {
  const element = rowElement(key);
  const observer = MockObserver.all.find((candidate) => candidate.targets.has(element));
  if (!observer) throw new Error(`no observer for ${key}`);
  act(() => observer.set(true, [element]));
}

/** Scroll one row out of the viewport. */
function leave(key: string) {
  const element = rowElement(key);
  const observer = MockObserver.all.find((candidate) => candidate.targets.has(element));
  act(() => observer?.set(false, [element]));
}

const mountedRows = () => document.querySelectorAll("[data-wall-mounted]");

/** The row id of a view's first salvo row, the one these tests scroll in. */
const rowKey = (viewId: string, phase: "salvo" | "entry" = "salvo") => {
  const row = wallRows().find((candidate) => candidate.view.id === viewId && candidate.phase === phase);
  if (!row) throw new Error(`no ${phase} row for ${viewId}`);
  return row.key;
};

describe("/dev/units/wall rows", () => {
  it("lists every view of UNIT_VIEWS as a row label", () => {
    renderWall();
    for (const view of UNIT_VIEWS) {
      expect(screen.getAllByText(view.label).length, view.id).toBeGreaterThan(0);
    }
  });

  it("expands a view with looks into one row per look, and an entry view into salvo + entrance", () => {
    const rows = wallRows();
    // No `all` stack row: each look gets its own row instead.
    expect(rows.some((row) => row.unitId === "all")).toBe(false);
    // Three destroyer looks, salvo and entrance: six rows for one view.
    expect(rows.filter((row) => row.view.id === "destroyer")).toHaveLength(6);
    // A view without `?entry=` has a salvo row only.
    expect(rows.filter((row) => row.view.id === "map")).toHaveLength(1);
    // Labels always name the view and the phase.
    expect(wallRowLabel(rows.find((row) => row.view.id === "map")!)).toContain("salvo");
    expect(wallRowLabel(rows.find((row) => row.view.id === "battle" && row.phase === "entry")!)).toContain(
      "entrance",
    );
  });

  it("shows both card versions side by side, each with an open-alone link", () => {
    renderWall();
    enter(rowKey("battle"));
    const row = rowElement(rowKey("battle"));
    expect(row.querySelectorAll("[data-wall-version]")).toHaveLength(2);
    const alone = within(row)
      .getAllByRole("link", { name: /open alone/ })
      .map((link) => link.getAttribute("href"));
    expect(alone).toEqual([
      "/dev/units?view=battle&version=1",
      "/dev/units?view=battle&version=2",
    ]);
    // The entrance row links to the entrance of the single page.
    enter(rowKey("battle", "entry"));
    expect(
      within(rowElement(rowKey("battle", "entry"))).getAllByRole("link", { name: /open alone/ })[0],
    ).toHaveAttribute("href", "/dev/units?view=battle&version=1&entry=1");
  });
});

describe("/dev/units/wall mounting", () => {
  it("mounts only the rows that intersect, and unmounts a row that leaves", () => {
    renderWall();
    expect(mountedRows()).toHaveLength(0);
    expect(document.querySelectorAll("[data-wall-placeholder]").length).toBe(wallRows().length);

    enter(rowKey("battle"));
    expect(mountedRows()).toHaveLength(1);
    expect(rowElement(rowKey("battle")).querySelector("[data-fleet]")).not.toBeNull();

    leave(rowKey("battle"));
    expect(mountedRows()).toHaveLength(0);
    expect(rowElement(rowKey("battle")).querySelector("[data-fleet]")).toBeNull();
  });

  it("starts a mounted row from 0 and replays it on a loop", () => {
    vi.useFakeTimers();
    renderWall();
    enter(rowKey("battle"));
    const nonce = () =>
      rowElement(rowKey("battle")).querySelector("[data-loop-nonce]")?.getAttribute("data-loop-nonce");
    const first = nonce();
    expect(first).toBeTruthy();

    act(() => void vi.advanceTimersByTime(SALVO_LOOP_MS - 1));
    expect(nonce()).toBe(first);
    act(() => void vi.advanceTimersByTime(2));
    expect(nonce()).not.toBe(first);
  });

  it("gives an entrance the longer loop of the two", () => {
    expect(ENTRY_LOOP_MS).toBeGreaterThan(SALVO_LOOP_MS);
    // Long enough for the Prototype War Sun's 10 s emergence (page docs: 3.4-8.2 s of it).
    expect(ENTRY_LOOP_MS).toBeGreaterThanOrEqual(11000);
  });

  it("contains the fixed battle overlay inside the row, so the page still scrolls", () => {
    renderWall();
    enter(rowKey("battle"));
    const frame = document.querySelector('[data-wall-frame="battle-one-salvo-1"]');
    if (!(frame instanceof HTMLElement)) throw new Error("no battle frame");
    // A transformed ancestor is the containing block of `position: fixed` children, and a scale.
    expect(frame.style.position).toBe("absolute");
    expect(frame.style.transformOrigin).toBe("top left");
    expect(frame.style.transform).toContain("scale(");
    expect(frame.style.overflow).toBe("hidden");

    const box = document.querySelector('[data-wall-frame-box="battle-one-salvo-1"]');
    if (!(box instanceof HTMLElement)) throw new Error("no frame box");
    // A transform leaves layout alone: the box around it reserves the scaled height.
    expect(parseFloat(box.style.height)).toBe(PREVIEW_HEIGHT_PX);
    expect(box.contains(frame)).toBe(true);

    const overlay = frame.querySelector('[data-kind="space"]');
    if (!(overlay instanceof HTMLElement)) throw new Error("no battle overlay");
    // The battle overlay is `position: fixed; inset: 0`: it must fill a sized box, not the viewport.
    const sized = overlay.parentElement;
    if (!(sized instanceof HTMLElement)) throw new Error("no battle frame for the overlay");
    expect(sized.style.height).toBe(PREVIEW_HEIGHT);
    expect(sized.style.position).toBe("relative");
    expect(sized.style.transform).toBe("translateZ(0)");
    expect(frame.contains(overlay)).toBe(true);
  });

  it("scales both versions to fit the measured row width", () => {
    renderWall();
    enter(rowKey("battle"));
    const row = rowElement(rowKey("battle"));
    const content = row.querySelector("[data-wall-mounted]");
    if (!(content instanceof Element)) throw new Error("no mounted content");
    // A 1440 px window: the row's content box is the window inside the section's 16 px paddings.
    resize(content, 1408, 0);

    const columns = [...row.querySelectorAll("[data-wall-version]")] as HTMLElement[];
    expect(columns.map((column) => column.style.width)).toEqual(["692px", "692px"]);
    expect(wallColumnWidth(1408, 2)).toBe(692);
    // Both columns plus the gap are exactly the measured row: nothing is cut off.
    expect(692 * 2 + PREVIEW_GAP).toBe(1408);

    const scale = wallScale(692, PREVIEW_WIDTH);
    expect(scale).toBeLessThan(1);
    const frames = [...row.querySelectorAll("[data-wall-frame]")] as HTMLElement[];
    expect(frames.map((frame) => frame.style.transform)).toEqual([`scale(${scale})`, `scale(${scale})`]);
    const boxes = [...row.querySelectorAll("[data-wall-frame-box]")] as HTMLElement[];
    for (const box of boxes) expect(parseFloat(box.style.height)).toBeCloseTo(PREVIEW_HEIGHT_PX * scale, 5);
  });

  it("fits a wider canvas by its own measured width", () => {
    renderWall();
    enter(rowKey("map"));
    const row = rowElement(rowKey("map"));
    const content = row.querySelector("[data-wall-mounted]");
    if (!(content instanceof Element)) throw new Error("no mounted content");
    resize(content, 1408, 0);
    const frame = row.querySelector("[data-wall-frame]");
    if (!(frame instanceof HTMLElement)) throw new Error("no map frame");
    // The map view is two 780 px panels: it measures wider than a battle canvas.
    resize(frame, 1608, 900);
    expect(frame.style.transform).toBe(`scale(${wallScale(1408, 1608)})`);
    const box = frame.parentElement;
    if (!(box instanceof HTMLElement)) throw new Error("no frame box");
    expect(parseFloat(box.style.height)).toBeCloseTo(900 * wallScale(1408, 1608), 5);
  });
});

describe("/dev/units/wall filters", () => {
  const rowLabels = () =>
    [...document.querySelectorAll("[data-wall-row]")].map((element) => element.getAttribute("aria-label") ?? "");

  it("narrows the list to one phase", () => {
    renderWall();
    expect(rowLabels()).toHaveLength(wallRows().length);

    fireEvent.click(screen.getByRole("radio", { name: "Entrance" }));
    const entrance = wallRows().filter((row) => row.phase === "entry");
    expect(rowLabels()).toHaveLength(entrance.length);
    expect(document.querySelectorAll('[data-wall-phase="salvo"]')).toHaveLength(0);

    fireEvent.click(screen.getByRole("radio", { name: "Salvo" }));
    expect(document.querySelectorAll('[data-wall-phase="entry"]')).toHaveLength(0);

    fireEvent.click(screen.getByRole("radio", { name: "Both" }));
    expect(rowLabels()).toHaveLength(wallRows().length);
  });

  it("filters on the row label", () => {
    renderWall();
    fireEvent.change(screen.getByRole("searchbox", { name: "Filter" }), {
      target: { value: "Hel-Titan" },
    });
    const labels = rowLabels();
    expect(labels.length).toBeGreaterThan(0);
    expect(labels.length).toBeLessThan(wallRows().length);
    for (const label of labels) expect(label.toLowerCase()).toContain("hel-titan");
  });
});
