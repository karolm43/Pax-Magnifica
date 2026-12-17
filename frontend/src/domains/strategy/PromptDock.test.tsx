/*
 * The strategy primary dock joins the floating window stack (T-0456): a newer decision window
 * (fleet pool) opens in front, the dock waits concealed with its picks kept and is named in the
 * front window's header; the Decisions column yields to the dock like to any other window.
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppModal, useFloatingStack } from "@/shared/ui/AppModal";
import { DecisionFrame } from "@/shared/ui/DecisionFrame";
import { DecisionColumn } from "@/domains/offers/DecisionColumn";
import { useAppStore } from "@/state/appStore";
import { PromptDock, dockSideFor, pickPositions, tileBox } from "./PromptDock";

const DOCK = "Construction - place a structure";

/** Local state of the dock's content (Construction's planet pick): must survive waiting. */
function Picker() {
  const [pick, setPick] = useState<string | null>(null);
  return (
    <button type="button" onClick={() => setPick("Mecatol Rex")}>
      {pick ? `Picked ${pick}` : "Pick a planet"}
    </button>
  );
}

function Screen({ fleetPool }: { fleetPool: boolean }) {
  return (
    <>
      <PromptDock label={DOCK}>
        <Picker />
      </PromptDock>
      <AppModal floating opened={fleetPool} minimizable onClose={() => undefined} title="Fleet pool exceeded">
        pick ships
      </AppModal>
    </>
  );
}

afterEach(() => {
  act(() => useFloatingStack.setState({ order: [] }));
});

describe("PromptDock in the floating window stack (T-0456)", () => {
  it("waits behind a newer window with its picks kept, then comes back", () => {
    const view = render(<Screen fleetPool={false} />);
    expect(screen.getByRole("dialog", { name: DOCK })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Pick a planet" }));

    act(() => view.rerender(<Screen fleetPool />));
    const front = screen.getByRole("dialog", { name: "Fleet pool exceeded" });
    // The dock is concealed (not unmounted) and never paints over the front window.
    expect(screen.queryByRole("dialog", { name: DOCK })).toBeNull();
    expect(screen.getByText("Picked Mecatol Rex")).not.toBeVisible();
    // Named twice: the front window's header handle and the dock's own pill.
    expect(within(front).getByRole("button", { name: `Show waiting window: ${DOCK}` })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: DOCK })).toBeInTheDocument();

    act(() => view.rerender(<Screen fleetPool={false} />));
    expect(screen.getByRole("dialog", { name: DOCK })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Picked Mecatol Rex" })).toBeVisible();
    expect(screen.queryByRole("button", { name: DOCK })).toBeNull();
  });

  it("the front window's handle brings the dock to the front, and the dock names the window behind", () => {
    render(<Screen fleetPool />);
    const front = screen.getByRole("dialog", { name: "Fleet pool exceeded" });
    fireEvent.click(within(front).getByRole("button", { name: `Show waiting window: ${DOCK}` }));
    const dock = screen.getByRole("dialog", { name: DOCK });
    expect(screen.queryByRole("dialog", { name: "Fleet pool exceeded" })).toBeNull();
    expect(
      within(dock).getByRole("button", { name: "Show waiting window: Fleet pool exceeded" }),
    ).toBeInTheDocument();
  });

  it("minimizing the dock leaves the stack; restoring its pill brings it back in front", () => {
    render(<PromptDock label={DOCK}>body</PromptDock>);
    fireEvent.click(screen.getByRole("button", { name: "Minimize to see the board" }));
    expect(screen.queryByRole("dialog", { name: DOCK })).toBeNull();
    expect(useFloatingStack.getState().order).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: DOCK }));
    expect(screen.getByRole("dialog", { name: DOCK })).toBeInTheDocument();
    expect(useFloatingStack.getState().order.map((e) => e.label)).toEqual([DOCK]);
  });

  it("restoring the dock from its pill puts keyboard focus inside the dock (T-0515)", () => {
    render(<PromptDock label={DOCK}><Picker /></PromptDock>);
    fireEvent.click(screen.getByRole("button", { name: "Minimize to see the board" }));
    fireEvent.click(screen.getByRole("button", { name: DOCK }));
    const dock = screen.getByRole("dialog", { name: DOCK });
    expect(dock).toBeVisible();
    // Focus landed on a control of the restored window, not on the (unmounted) pill/body.
    expect(document.activeElement).not.toBe(document.body);
    expect(dock.contains(document.activeElement)).toBe(true);
    expect(screen.getByRole("button", { name: "Minimize to see the board" })).toBe(document.activeElement);
  });

  it("minimizing the dock keeps its picks and releases the Decisions column (T-0457)", async () => {
    function WithColumn() {
      return (
        <>
          <DecisionColumn
            required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />}
            optional={null}
            onMinimize={() => {}}
          />
          <PromptDock label={DOCK}>
            <Picker />
          </PromptDock>
        </>
      );
    }
    render(<WithColumn />);
    fireEvent.click(screen.getByRole("button", { name: "Pick a planet" }));
    const region = screen.getByRole("region", { name: "Decisions" });
    await act(async () => {
      await Promise.resolve();
    });
    expect(region).toHaveAttribute("data-collapsed");
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Minimize to see the board" }));
      await Promise.resolve();
    });
    // Concealed, not unmounted; a minimized dock is no window the column must yield to.
    expect(screen.queryByRole("dialog", { name: DOCK })).toBeNull();
    expect(screen.getByText("Picked Mecatol Rex")).not.toBeVisible();
    expect(region).not.toHaveAttribute("data-collapsed");
    // Its pill joins the shared tray; restoring brings the dock back with the pick.
    const tray = screen.getByRole("group", { name: "Minimized windows" });
    await act(async () => {
      fireEvent.click(within(tray).getByRole("button", { name: DOCK }));
      await Promise.resolve();
    });
    expect(screen.getByRole("button", { name: "Picked Mecatol Rex" })).toBeVisible();
  });

  it("a minimized dock ignores Enter and Esc (T-0457)", () => {
    const onUse = vi.fn();
    const onSkip = vi.fn();
    render(
      <PromptDock label={DOCK}>
        <DecisionFrame ariaLabel="Decision: Construction" title="Construction" onUse={onUse} onSkip={onSkip} />
      </PromptDock>,
    );
    // Shown: the dock's frame answers its keys.
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).toHaveBeenCalledTimes(1);
    expect(onSkip).toHaveBeenCalledTimes(1);
    // Minimized: still mounted (picks kept), but a decision the player cannot see never answers.
    fireEvent.click(screen.getByRole("button", { name: "Minimize to see the board" }));
    fireEvent.keyDown(window, { key: "Enter" });
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onUse).toHaveBeenCalledTimes(1);
    expect(onSkip).toHaveBeenCalledTimes(1);
  });

  it("the Decisions column collapses to its bar while the dock is open", async () => {
    function WithColumn({ dock }: { dock: boolean }) {
      return (
        <>
          <DecisionColumn
            required={<DecisionFrame ariaLabel="Decision: A" title="A" onUse={() => {}} />}
            optional={null}
            onMinimize={() => {}}
          />
          {dock ? <PromptDock label={DOCK}>body</PromptDock> : null}
        </>
      );
    }
    const view = render(<WithColumn dock={false} />);
    const region = screen.getByRole("region", { name: "Decisions" });
    expect(region).not.toHaveAttribute("data-collapsed");
    await act(async () => {
      view.rerender(<WithColumn dock />);
      await Promise.resolve();
    });
    expect(screen.getByRole("dialog", { name: DOCK })).toBeInTheDocument();
    expect(region).toHaveAttribute("data-collapsed");
    expect(screen.queryByRole("group", { name: "Decision: A" })).toBeNull();
  });
});

/*
 * T-0497 (PT-14, playtest pax-3p shot 000048): Construction's top-centre dock covered the top
 * seat's planets it asked the player to click. While a map pick is active, a dock whose top
 * rectangle covers a target steps aside to the side edge with fewer targets.
 */
describe("PromptDock steps aside from map-pick targets (T-0497)", () => {
  const box = (left: number, top: number, width: number, height: number) => ({
    left,
    top,
    right: left + width,
    bottom: top + height,
  });
  // 1366 px viewport, 560 px dock at the top centre (403..963, 120..340), 460 px side bands.
  const DOCK_BOX = box(403, 120, 560, 220);

  it("stays at the top when no target is under it", () => {
    expect(dockSideFor(DOCK_BOX, [box(500, 400, 120, 104)], 1366, 460)).toBe("top");
    expect(dockSideFor(DOCK_BOX, [], 1366, 460)).toBe("top");
  });

  it("steps to the side band holding fewer targets", () => {
    // Top seat under the dock, a second target in the left band -> right edge.
    const covered = box(600, 200, 120, 104); // in neither side band
    expect(dockSideFor(DOCK_BOX, [covered, box(300, 600, 120, 104)], 1366, 460)).toBe("right");
    // Second target in the right band instead -> left edge.
    expect(dockSideFor(DOCK_BOX, [covered, box(1000, 600, 120, 104)], 1366, 460)).toBe("left");
  });

  it("on a tie it moves away from the covered targets", () => {
    expect(dockSideFor(DOCK_BOX, [box(560, 200, 120, 104)], 1366, 460)).toBe("right");
    expect(dockSideFor(DOCK_BOX, [box(700, 200, 120, 104)], 1366, 460)).toBe("left");
  });

  it("maps picked planets to the tiles that hold them, plus picked systems", () => {
    const tiles = {
      "101": { planets: { jord: {} } },
      "102": { planets: { mr: {} } },
      "103": { planets: {} },
    } as unknown as Parameters<typeof pickPositions>[1];
    expect(pickPositions({ systems: ["205"], planets: ["jord"] }, tiles)).toEqual(["101", "205"]);
    expect(pickPositions(null, tiles)).toEqual([]);
  });

  describe("rendered", () => {
    let rects: Map<Element, DOMRect>;
    let visuals: Map<string, HTMLElement>;
    let scrollerEl: HTMLElement;
    let dockTop: ReturnType<typeof box>;
    let observers: Array<{ targets: Set<Element>; trigger: () => void }>;
    afterEach(() => {
      vi.restoreAllMocks();
      vi.unstubAllGlobals();
      document.querySelectorAll('[id="tile-201"], [id="tile-305"]').forEach((el) => el.remove());
      scrollerEl?.remove();
      act(() => useAppStore.setState({ mapPicks: [], mapPick: null }));
    });

    const domRect = (b: ReturnType<typeof box>) =>
      ({ ...b, x: b.left, y: b.top, width: b.right - b.left, height: b.bottom - b.top }) as DOMRect;

    /** Like `MapTile`: a 0x0 `#tile-<position>` anchor inside the map scroller, hex image as its visual. */
    function tile(position: string, b: ReturnType<typeof box>) {
      const el = document.createElement("div");
      el.id = `tile-${position}`;
      const hex = document.createElement("div");
      hex.setAttribute("data-map-tile-visual", "true");
      el.appendChild(hex);
      scrollerEl.appendChild(el);
      rects.set(hex, domRect(b));
      visuals.set(position, hex);
      return hex;
    }

    function setup() {
      rects = new Map();
      visuals = new Map();
      observers = [];
      dockTop = box(232, 120, 560, 220);
      vi.stubGlobal(
        "ResizeObserver",
        class FakeResizeObserver {
          targets = new Set<Element>();
          constructor(private readonly callback: ResizeObserverCallback) {
            observers.push(this);
          }
          observe(el: Element) {
            this.targets.add(el);
          }
          disconnect() {
            this.targets.clear();
          }
          trigger() {
            this.callback([], this as unknown as ResizeObserver);
          }
        },
      );
      vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (
        this: HTMLElement,
      ) {
        if (this.getAttribute("role") === "dialog") return domRect(dockTop);
        return rects.get(this) ?? domRect(box(0, 0, 0, 0));
      });
      // The main map scroller (`PannableMapView`): `.dragscroll` + `data-table-scroller`.
      scrollerEl = document.createElement("div");
      scrollerEl.className = "dragscroll";
      scrollerEl.setAttribute("data-table-scroller", "");
      document.body.appendChild(scrollerEl);
      // jsdom's viewport is 1024 px wide; the dock spans 232..792 at the top centre.
      tile("201", box(600, 200, 120, 104)); // under the dock, right of centre
      tile("305", box(400, 700, 120, 104)); // far below the dock
    }

    /** Scheduled re-measures run on requestAnimationFrame; give jsdom a couple of frames. */
    const flushFrames = async () => {
      await act(async () => {
        await new Promise((r) => setTimeout(r, 50));
      });
    };

    const pickSystems = (systems: string[]) =>
      act(() => useAppStore.setState({ mapPick: { systems, planets: [], onPick: () => {} } }));

    it("a tile is measured by its visual only, not by nested content or transient overlays", () => {
      setup();
      const anchor = scrollerEl.querySelector('[id="tile-201"]')!;
      // Nested like MapTile: anchor > tileContainer (0x0) > planet circle, plus a context
      // menu sibling with a huge box. Neither may widen the measured tile box.
      const container = document.createElement("div");
      const planet = document.createElement("div");
      container.appendChild(planet);
      anchor.appendChild(container);
      rects.set(planet, domRect(box(700, 180, 48, 48)));
      const menu = document.createElement("div");
      anchor.appendChild(menu);
      rects.set(menu, domRect(box(0, 0, 900, 900)));
      expect(tileBox(anchor)).toEqual({ left: 600, top: 200, right: 720, bottom: 304 });
      expect(tileBox(document.createElement("div"))).toBeNull();
    });

    it("a dock over a target steps aside; without a covered target it sits at the top", () => {
      setup();
      render(<PromptDock label={DOCK}>body</PromptDock>);
      const dock = screen.getByRole("dialog", { name: DOCK });
      expect(dock).not.toHaveAttribute("data-dock-side");

      pickSystems(["201"]);
      expect(dock).toHaveAttribute("data-dock-side", "left");

      // Only a target below the dock: back to the top centre (measured against the top rectangle).
      pickSystems(["305"]);
      expect(dock).not.toHaveAttribute("data-dock-side");

      pickSystems(["201"]);
      expect(dock).toHaveAttribute("data-dock-side", "left");
      // The pick ends (planet placed, window answered): the dock returns to the top.
      act(() => useAppStore.setState({ mapPick: null }));
      expect(dock).not.toHaveAttribute("data-dock-side");
    });

    it("scrolling the map scroller (the pan signal) re-measures and steps the dock aside", async () => {
      setup();
      render(<PromptDock label={DOCK}>body</PromptDock>);
      const dock = screen.getByRole("dialog", { name: DOCK });
      pickSystems(["305"]);
      expect(dock).not.toHaveAttribute("data-dock-side");

      // Pan the map so the target tile slides under the top-centre dock.
      rects.set(visuals.get("305")!, domRect(box(600, 200, 120, 104)));
      fireEvent.scroll(scrollerEl);
      await flushFrames();
      expect(dock).toHaveAttribute("data-dock-side", "left");
    });

    it("resizing the map area (ResizeObserver) re-measures the same way", async () => {
      setup();
      render(<PromptDock label={DOCK}>body</PromptDock>);
      const dock = screen.getByRole("dialog", { name: DOCK });
      pickSystems(["305"]);
      expect(dock).not.toHaveAttribute("data-dock-side");
      expect(observers.some((o) => o.targets.has(scrollerEl))).toBe(true);

      rects.set(visuals.get("305")!, domRect(box(600, 200, 120, 104)));
      act(() => observers.forEach((o) => o.trigger()));
      await flushFrames();
      expect(dock).toHaveAttribute("data-dock-side", "left");
    });

    it("the top rectangle is refreshed while stepped aside (resize)", async () => {
      setup();
      render(<PromptDock label={DOCK}>body</PromptDock>);
      const dock = screen.getByRole("dialog", { name: DOCK });
      pickSystems(["201"]);
      expect(dock).toHaveAttribute("data-dock-side", "left");

      // The window shrinks/reflows so the top-centre dock no longer covers tile 201
      // (600..720): a stale top rect would keep the dock aside.
      dockTop = box(0, 120, 560, 220);
      fireEvent(window, new Event("resize"));
      await flushFrames();
      expect(dock).not.toHaveAttribute("data-dock-side");
    });

    it("tile lookup is scoped to the main map scroller, not a duplicate id elsewhere", () => {
      setup();
      // An embedded MapTile (SystemDossier) duplicates `tile-201` outside the scroller,
      // first in document order and far from the dock.
      const dup = document.createElement("div");
      dup.id = "tile-201";
      const dupVisual = document.createElement("div");
      dupVisual.setAttribute("data-map-tile-visual", "true");
      dup.appendChild(dupVisual);
      rects.set(dupVisual, domRect(box(400, 700, 120, 104)));
      document.body.prepend(dup);

      render(<PromptDock label={DOCK}>body</PromptDock>);
      const dock = screen.getByRole("dialog", { name: DOCK });
      pickSystems(["201"]);
      expect(dock).toHaveAttribute("data-dock-side", "left");
    });

    it("the CSS moves a stepped-aside dock to the side edge, below the zoom float on the right", () => {
      const css = readFileSync(resolve(__dirname, "StrategyPrompt.module.css"), "utf8");
      expect(css).toMatch(/\.topDock\[data-dock-side\]\s*\{[^}]*transform:\s*none/);
      expect(css).toMatch(/\.topDock\[data-dock-side="left"\]\s*\{[^}]*left:\s*16px/);
      expect(css).toMatch(/\.topDock\[data-dock-side="right"\]\s*\{[^}]*right:\s*calc\(var\(--activity-w, 0px\) \+ 16px\)/);
      // Right side dock sits below the zoom float (`--map-viewport-top` + 12 px + 36 px tall + gap).
      expect(css).toMatch(
        /\.topDock\[data-dock-side="right"\]\s*\{[^}]*top:\s*max\([^}]*--map-viewport-top[^}]*36px/,
      );
    });
  });
});
