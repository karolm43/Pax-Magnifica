import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { leaveCleanView, toggleCleanView } from "@/domains/navigation/cleanView";
import { useMainTabStore } from "@/domains/navigation/mainTabStore";
import { useTableNav } from "@/domains/navigation/tableNav";
import { useAppStore, useSettingsStore } from "@/state/appStore";
import { TUTORIAL_ATTR, TUTORIAL_TARGETS, type TutorialTargetId } from "./targets";
import { tourChapter, type TourChapterId } from "./tourSteps";
import { TutorialTour } from "./TutorialTour";
import { useTutorialStore } from "./tutorialStore";

vi.mock("@/hooks/useViewerSeat", () => ({ useViewerSeat: () => ({ faction: "sol" }) }));

const initial = useTutorialStore.getState();
const s = () => useTutorialStore.getState();
const title = (chapter: TourChapterId, id: string) =>
  tourChapter(chapter).steps.find((t) => t.id === id)!.title;

/** A mounted, visible tutorial target (jsdom has no layout: the rect is stubbed). */
function mountTarget(id: TutorialTargetId, rect = { top: 100, left: 100, width: 200, height: 80 }) {
  const node = document.createElement("div");
  node.setAttribute(TUTORIAL_ATTR, id);
  node.getBoundingClientRect = () =>
    ({ ...rect, right: rect.left + rect.width, bottom: rect.top + rect.height, x: rect.left, y: rect.top }) as DOMRect;
  document.body.appendChild(node);
  return node;
}

function renderTour() {
  return render(
    <MemoryRouter initialEntries={["/game/g1"]}>
      <Routes>
        <Route path="/game/:mapid" element={<TutorialTour offerDelayMs={0} />} />
      </Routes>
    </MemoryRouter>,
  );
}

const calloutTitle = () => screen.getByRole("heading", { level: 3 }).textContent;

beforeEach(() => {
  localStorage.clear();
  leaveCleanView();
  useMainTabStore.setState({ current: "map", request: null });
  useTableNav.setState({ view: "board", spot: null, boardPlace: null });
  useTutorialStore.setState(
    { ...initial, chapter: null, tour: null, tourDone: [], tourOffered: false, tourSeenGames: [], tipsDisabled: false, seenTips: [], pulseTarget: null },
    true,
  );
});

afterEach(() => {
  document.querySelectorAll(`[${TUTORIAL_ATTR}]`).forEach((n) => n.remove());
  vi.useRealTimers();
});

describe("TutorialTour - offer", () => {
  it("offers the tour on the first visit and starts it", async () => {
    const user = userEvent.setup();
    mountTarget(TUTORIAL_TARGETS.map);
    renderTour();
    const offer = screen.getByRole("dialog", { name: "Screen tour" });
    expect(offer).toHaveTextContent("Take a tour of the screen, in short chapters?");
    await user.click(screen.getByRole("button", { name: "Start tour" }));
    expect(screen.queryByRole("dialog", { name: "Screen tour" })).toBeNull();
    expect(screen.getByRole("dialog", { name: title("board", "map") })).toBeInTheDocument();
  });

  it("Not now remembers the game; Skip all also disables tips", async () => {
    const user = userEvent.setup();
    const { unmount } = renderTour();
    await user.click(screen.getByRole("button", { name: "Not now" }));
    expect(screen.queryByRole("dialog", { name: "Screen tour" })).toBeNull();
    expect(s().tourSeenGames).toEqual(["g1"]);
    expect(s().tipsDisabled).toBe(false);
    unmount();

    useTutorialStore.setState({ tourSeenGames: [] });
    renderTour();
    await user.click(screen.getByRole("button", { name: "Skip all" }));
    expect(screen.queryByRole("dialog", { name: "Screen tour" })).toBeNull();
    expect(s().tipsDisabled).toBe(true);
  });

  it("leads to the list of chapters", async () => {
    const user = userEvent.setup();
    renderTour();
    await user.click(screen.getByRole("button", { name: "Choose a chapter" }));
    expect(s().chapter).toBe("tour");
    expect(s().tourSeenGames).toEqual(["g1"]);
  });

  it("waits while a full-screen window covers the table", () => {
    vi.useFakeTimers();
    const setup = document.createElement("div");
    setup.setAttribute("data-fullscreen-overlay", "");
    document.body.appendChild(setup);
    renderTour();
    expect(screen.queryByRole("dialog", { name: "Screen tour" })).toBeNull();
    setup.remove();
    act(() => void vi.advanceTimersByTime(2000));
    expect(screen.getByRole("dialog", { name: "Screen tour" })).toBeInTheDocument();
  });

  it("does not offer again in a game already seen", () => {
    useTutorialStore.setState({ tourSeenGames: ["g1"] });
    renderTour();
    expect(screen.queryByRole("dialog", { name: "Screen tour" })).toBeNull();
  });
});

describe("TutorialTour - running", () => {
  beforeEach(() => {
    mountTarget(TUTORIAL_TARGETS.map, { top: 0, left: 0, width: 1024, height: 768 });
    mountTarget(TUTORIAL_TARGETS.phasePanel);
    mountTarget(TUTORIAL_TARGETS.hand, { top: 650, left: 200, width: 500, height: 100 });
  });

  it("walks Next / Back over the steps on screen and goes on to the next chapter", async () => {
    const user = userEvent.setup();
    act(() => s().startTour("turn"));
    renderTour();
    // Strategy Cards and the turn panel are not mounted: skipped. No coach: the phase panel.
    expect(calloutTitle()).toBe(title("turn", "phase"));
    expect(screen.getByLabelText("Step 1 of 3")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Back/ })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(calloutTitle()).toBe(title("turn", "coach"));
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(calloutTitle()).toBe(title("turn", "hold"));
    await user.click(screen.getByRole("button", { name: /Back/ }));
    expect(calloutTitle()).toBe(title("turn", "coach"));
    await user.click(screen.getByRole("button", { name: "Next" }));
    await user.click(screen.getByRole("button", { name: "Next: Cards" }));
    expect(s().tourDone).toEqual(["turn"]);
    expect(calloutTitle()).toBe(title("cards", "hand"));
  });

  it("Stop here on the last step keeps the chapter as finished", async () => {
    const user = userEvent.setup();
    act(() => s().startTour("cards"));
    act(() => s().setTourStep(4));
    renderTour();
    await user.click(screen.getByRole("button", { name: "Stop here" }));
    expect(s().tour).toBeNull();
    expect(s().tourDone).toEqual(["cards"]);
    expect(s().tourSeenGames).toEqual(["g1"]);
  });

  it("finishes after the last chapter", async () => {
    const user = userEvent.setup();
    act(() => s().startTour("table"));
    renderTour();
    // Only the steps on the map have a region here.
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(calloutTitle()).toBe(title("table", "clean"));
    await user.click(screen.getByRole("button", { name: "Finish" }));
    expect(s().tour).toBeNull();
    expect(s().tourDone).toEqual(["table"]);
  });

  it("keyboard: arrows move, Escape ends", async () => {
    const user = userEvent.setup();
    act(() => s().startTour("cards"));
    renderTour();
    await user.keyboard("{ArrowRight}");
    expect(calloutTitle()).toBe(title("cards", "read"));
    await user.keyboard("{ArrowLeft}");
    expect(calloutTitle()).toBe(title("cards", "hand"));
    await user.keyboard("{Escape}");
    expect(s().tour).toBeNull();
  });

  it("Escape first leaves what the player opened: the clean view, then the tour", async () => {
    const user = userEvent.setup();
    act(() => s().startTour("table"));
    act(() => s().setTourStep(4));
    renderTour();
    act(() => toggleCleanView());
    await user.keyboard("{Escape}");
    expect(s().tour).not.toBeNull();
    act(() => toggleCleanView());
    await user.keyboard("{Escape}");
    expect(s().tour).toBeNull();
  });

  it("skips a step whose region is not on screen", () => {
    act(() => s().startTour("turn"));
    act(() => s().setTourStep(3));
    renderTour();
    expect(calloutTitle()).toBe(title("turn", "hold"));
  });

  it("close and Skip all end the tour", async () => {
    const user = userEvent.setup();
    act(() => s().startTour("cards"));
    renderTour();
    await user.click(screen.getByRole("button", { name: "Close tour" }));
    expect(s().tour).toBeNull();
    expect(s().tourDone).toEqual([]);
    act(() => s().startTour("cards"));
    await user.click(screen.getByRole("button", { name: "Skip all" }));
    expect(s().tour).toBeNull();
    expect(s().tipsDisabled).toBe(true);
  });

  it("no region at all: goes through to the end instead of getting stuck", () => {
    vi.useFakeTimers();
    document.querySelectorAll(`[${TUTORIAL_ATTR}]`).forEach((n) => n.remove());
    act(() => s().startTour("cards"));
    renderTour();
    for (let i = 0; i < 400 && s().tour; i++) act(() => void vi.advanceTimersByTime(200));
    expect(s().tour).toBeNull();
  });
});

describe("TutorialTour - other tabs", () => {
  /** Stands in for `GameMapPage`: opens the tab the tour asks for, with its region. */
  function followTabs() {
    return useMainTabStore.subscribe((state, before) => {
      if (state.request === before.request || !state.request) return;
      const { tab } = state.request;
      if (tab === state.current) return;
      document.querySelector(`[${TUTORIAL_ATTR}="objectives-tab"]`)?.remove();
      if (tab === "objectives") mountTarget(TUTORIAL_TARGETS.objectivesTab);
      useMainTabStore.setState({ current: tab });
    });
  }

  it("a step opens its tab, and the tour ends where it began", async () => {
    const user = userEvent.setup();
    const stop = followTabs();
    mountTarget(TUTORIAL_TARGETS.mainTabs);
    act(() => s().startTour("tabs"));
    renderTour();
    expect(calloutTitle()).toBe(title("tabs", "tabs"));
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByRole("heading", { name: title("tabs", "objectives") })).toBeInTheDocument();
    expect(useMainTabStore.getState().current).toBe("objectives");
    await user.click(screen.getByRole("button", { name: "Close tour" }));
    expect(useMainTabStore.getState().current).toBe("map");
    stop();
  });
});

describe("TutorialTour - trying things out", () => {
  it("ticks the task off when the player does it; Next works without it", async () => {
    const user = userEvent.setup();
    mountTarget(TUTORIAL_TARGETS.map);
    mountTarget(TUTORIAL_TARGETS.mapToolbar);
    mountTarget(TUTORIAL_TARGETS.mapLenses);
    act(() => s().startTour("board"));
    act(() => s().setTourStep(1));
    renderTour();
    const task = () => screen.getByRole("status");
    expect(task()).toHaveTextContent("Try it: Zoom in or out");
    act(() => useAppStore.getState().handleZoomIn());
    expect(task()).toHaveTextContent("Done: Zoom in or out");
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(task()).toHaveTextContent("Try it: Right-click a system");
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(calloutTitle()).toBe(title("board", "lenses"));
  });

  it("a lens tried out is off again after the step", async () => {
    const user = userEvent.setup();
    mountTarget(TUTORIAL_TARGETS.map);
    mountTarget(TUTORIAL_TARGETS.mapLenses);
    act(() => s().startTour("board"));
    act(() => s().setTourStep(3));
    renderTour();
    const lens = () => useSettingsStore.getState().settings.planetTypesMode;
    expect(lens()).toBe(false);
    act(() => useSettingsStore.getState().handlers.togglePlanetTypesMode());
    expect(screen.getByRole("status")).toHaveTextContent("Done: Press Y");
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(lens()).toBe(false);
  });

  it("stays on the step when its region goes away because of the task", () => {
    vi.useFakeTimers();
    useTableNav.setState({ view: "areas", spot: { area: "sol" } });
    const bar = mountTarget(TUTORIAL_TARGETS.seatBar);
    act(() => s().startTour("around"));
    act(() => s().setTourStep(3));
    renderTour();
    act(() => {
      bar.remove();
      useTableNav.setState({ view: "board", spot: null });
      vi.advanceTimersByTime(5000);
    });
    expect(calloutTitle()).toBe(title("around", "back"));
    expect(screen.getByRole("status")).toHaveTextContent("Done: Press B");
  });
});

describe("TutorialTour - pulse", () => {
  it("rings the pulse target and clears it after a moment", () => {
    vi.useFakeTimers();
    useTutorialStore.setState({ tourSeenGames: ["g1"] });
    mountTarget(TUTORIAL_TARGETS.hand);
    renderTour();
    act(() => s().pulse(TUTORIAL_TARGETS.hand));
    expect(document.querySelector('[data-variant="pulse"]')).not.toBeNull();
    act(() => {
      vi.advanceTimersByTime(2600);
    });
    expect(s().pulseTarget).toBeNull();
    expect(document.querySelector('[data-variant="pulse"]')).toBeNull();
  });

  it("a click anywhere clears the pulse", async () => {
    useTutorialStore.setState({ tourSeenGames: ["g1"] });
    mountTarget(TUTORIAL_TARGETS.hand);
    renderTour();
    act(() => s().pulse(TUTORIAL_TARGETS.hand));
    await act(() => new Promise((r) => setTimeout(r, 5)));
    await userEvent.setup().click(document.body);
    expect(s().pulseTarget).toBeNull();
  });
});
