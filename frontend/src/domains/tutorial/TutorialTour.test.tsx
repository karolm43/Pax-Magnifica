import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { leaveCleanView, toggleCleanView } from "@/domains/navigation/cleanView";
import { useMainTabStore } from "@/domains/navigation/mainTabStore";
import { backToMap, useTableNav } from "@/domains/navigation/tableNav";
import { useChronicleStore } from "@/domains/chronicle/useChronicleStore";
import { useAppStore, useSettingsStore } from "@/state/appStore";
import { TUTORIAL_ATTR, TUTORIAL_TARGETS, type TutorialTargetId } from "./targets";
import { tourChapter, type TourChapterId } from "./tourSteps";
import { TutorialTour } from "./TutorialTour";
import { useTutorialStore } from "./tutorialStore";

vi.mock("@/hooks/useViewerSeat", () => ({ useViewerSeat: () => ({ faction: "sol" }) }));

/** The gate the component reads: tests move the game in and out of "needs you". */
let gate: {
  need: { key: string; kind: "turn" | "decision" } | null;
  offer: boolean;
  free: boolean;
  /** The game itself waits for the viewer, whatever windows they have opened (default: any need). */
  owes?: boolean;
} = {
  need: null,
  offer: true,
  free: false,
};
vi.mock("./gameNeed", () => ({
  useGameNeed: () => ({
    owes: gate.owes ?? gate.need !== null,
    need: gate.need,
    offer: gate.offer,
    free: gate.free,
  }),
}));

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

const tourTree = () => (
  <MemoryRouter initialEntries={["/game/g1"]}>
    <Routes>
      <Route path="/game/:mapid" element={<TutorialTour offerDelayMs={0} />} />
    </Routes>
  </MemoryRouter>
);

const calloutTitle = () => screen.getByRole("heading", { level: 3 }).textContent;

beforeEach(() => {
  localStorage.clear();
  gate = { need: null, offer: true, free: false };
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

  it("closing on the last step keeps the chapter as finished", async () => {
    const user = userEvent.setup();
    act(() => s().startTour("cards"));
    act(() => s().setTourStep(4));
    renderTour();
    await user.click(screen.getByRole("button", { name: "Close tour" }));
    expect(s().tour).toBeNull();
    expect(s().tourDone).toEqual(["cards"]);
    expect(s().tourSeenGames).toEqual(["g1"]);
  });

  it("carries on from the table to the status phase", async () => {
    const user = userEvent.setup();
    act(() => s().startTour("table"));
    renderTour();
    // Only the steps on the map have a region here.
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(calloutTitle()).toBe(title("table", "clean"));
    // "At the table" is no longer the last chapter: the status and agenda phases follow it.
    await user.click(screen.getByRole("button", { name: "Next: Status phase" }));
    expect(s().tour).toEqual({ chapter: "status", step: 0 });
    expect(s().tourDone).toContain("table");
  });

  it("finishes after the last chapter", async () => {
    const user = userEvent.setup();
    ["mecatol-rex", "objectives", "agenda-card", "agenda-seats", "agenda-outcomes"].forEach(
      (id) => mountTarget(id as TutorialTargetId),
    );
    act(() => s().startTour("agenda"));
    renderTour();
    expect(calloutTitle()).toBe(title("agenda", "when"));
    for (const next of ["laws", "card", "vote", "outcome"]) {
      await user.click(screen.getByRole("button", { name: "Next" }));
      expect(calloutTitle()).toBe(title("agenda", next));
    }
    await user.click(screen.getByRole("button", { name: "Finish" }));
    expect(s().tour).toBeNull();
    expect(s().tourDone).toEqual(["agenda"]);
  });

  it("claims the screen only while it really draws something", async () => {
    // The map is on screen (mountTarget in this suite): the tour draws its callout.
    act(() => s().startTour("board"));
    renderTour();
    await waitFor(() => expect(s().tourShown).toBe(true));

    // With no region of the next chapter on screen the tour draws nothing: the live guide keeps
    // the card, a running tour is not enough to hide it.
    document.querySelectorAll(`[${TUTORIAL_ATTR}]`).forEach((node) => node.remove());
    act(() => s().startTour("agenda"));
    await waitFor(() => expect(s().tourShown).toBe(false));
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

  it("a folded tour line keeps its own small Back and Next", async () => {
    const user = userEvent.setup();
    act(() => s().startTour("board"));
    renderTour();
    const fold = screen.queryByRole("button", { name: "Fold to one line" });
    if (fold) await user.click(fold);
    expect(screen.getByRole("button", { name: "Next" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Back" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next" }));
    expect(s().tour?.step).not.toBe(0);
  });

  it("rings the viewer's home system for the right-click step", () => {
    mountTarget(TUTORIAL_TARGETS.ownSystem, { top: 300, left: 300, width: 120, height: 120 });
    act(() => s().startTour("board"));
    act(() => s().setTourStep(2));
    renderTour();
    expect(document.querySelector("[data-variant]")).not.toBeNull();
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

  it("close ends the tour", async () => {
    const user = userEvent.setup();
    act(() => s().startTour("cards"));
    renderTour();
    await user.click(screen.getByRole("button", { name: "Close tour" }));
    expect(s().tour).toBeNull();
    expect(s().tourDone).toEqual([]);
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

  it("the Back to the map button ticks the task and keeps the step on screen", async () => {
    const user = userEvent.setup();
    const bar = mountTarget(TUTORIAL_TARGETS.seatBar);
    const button = document.createElement("button");
    button.textContent = "Back to map";
    button.getBoundingClientRect = () =>
      ({ top: 110, left: 12, width: 150, height: 34, right: 162, bottom: 144, x: 12, y: 110 }) as DOMRect;
    button.addEventListener("click", () => backToMap());
    bar.appendChild(button);
    useTableNav.setState({ view: "areas", spot: { area: "sol" } });
    act(() => s().startTour("around"));
    act(() => s().setTourStep(3));
    renderTour();
    expect(screen.getByRole("status")).toHaveTextContent("Try it: Press B");

    await user.click(button);
    expect(screen.getByRole("status")).toHaveTextContent("Done: Press B");
  });

  it("the Chronicle task ticks when its window opens; the tour does not fold to the paused bar", () => {
    mountTarget(TUTORIAL_TARGETS.chronicle);
    act(() => s().startTour("story"));
    act(() => s().setTourStep(4));
    renderTour();
    expect(screen.getByRole("status")).toHaveTextContent("Try it: Open the Chronicle");

    act(() => useChronicleStore.getState().setOpen(true));
    expect(screen.getByRole("status")).toHaveTextContent("Done: Open the Chronicle");
    expect(screen.queryByRole("status", { name: "Tour paused" })).toBeNull();
    // A window the step itself asked for: the callout goes with it, above its backdrop.
    expect(document.querySelector("[data-tour-callout]")).toHaveAttribute("data-over-window");
  });

  it("the Read a card task ticks when a card in the hand is opened", async () => {
    const user = userEvent.setup();
    const hand = mountTarget(TUTORIAL_TARGETS.hand, { top: 650, left: 200, width: 500, height: 100 });
    const panel = document.createElement("div");
    panel.setAttribute("role", "tabpanel");
    const card = document.createElement("button");
    card.setAttribute("aria-label", "Card");
    card.getBoundingClientRect = () =>
      ({ top: 660, left: 220, width: 80, height: 60, right: 300, bottom: 720, x: 220, y: 660 }) as DOMRect;
    card.addEventListener("click", () => card.setAttribute("aria-expanded", "true"));
    panel.appendChild(card);
    hand.appendChild(panel);
    act(() => s().startTour("cards"));
    act(() => s().setTourStep(1));
    renderTour();
    expect(screen.getByRole("status")).toHaveTextContent("Try it: Open a card from any tab");

    await user.click(card);
    await act(() => new Promise((resolve) => setTimeout(resolve, 80)));
    expect(screen.getByRole("status")).toHaveTextContent("Done: Open a card from any tab");
  });
});

describe("TutorialTour - a Try it step and decision windows", () => {
  /** A window on screen: `asks` marks a real decision, else something the player only opened. */
  function mountWindow(asks: boolean) {
    const dialog = document.createElement("div");
    dialog.setAttribute("role", "dialog");
    dialog.setAttribute("data-open", "");
    dialog.setAttribute("aria-modal", "true");
    dialog.setAttribute("aria-label", asks ? "Secondary" : "Dossier");
    dialog.setAttribute("data-test-window", "");
    dialog.getBoundingClientRect = () =>
      ({ top: 200, left: 400, width: 480, height: 300, right: 880, bottom: 500, x: 400, y: 200 }) as DOMRect;
    if (asks) {
      const zone = document.createElement("div");
      zone.setAttribute("data-decision-zone", "");
      dialog.appendChild(zone);
    }
    document.body.appendChild(dialog);
  }

  afterEach(() => {
    document.querySelectorAll("[data-test-window]").forEach((node) => node.remove());
  });

  it.each([
    ["cards", 2],
    ["around", 4],
  ])("%s step %i: an unrelated decision window pauses the tour", async (chapter, index) => {
    mountTarget(TUTORIAL_TARGETS.map);
    mountTarget(TUTORIAL_TARGETS.hand);
    mountTarget(TUTORIAL_TARGETS.search);
    act(() => s().startTour(chapter as TourChapterId));
    act(() => s().setTourStep(index));
    const { rerender } = renderTour();
    expect(screen.queryByRole("status", { name: "Tour paused" })).toBeNull();

    await act(async () => {
      mountWindow(true);
      // The screen is read in the frame's animation callback (one read per burst).
      await new Promise((resolve) => requestAnimationFrame(() => resolve(null)));
    });
    gate = {
      need: { key: "window:dialog::Secondary", kind: "decision" },
      owes: false,
      offer: false,
      free: true,
    };
    rerender(tourTree());
    expect(screen.getByRole("status", { name: "Tour paused" })).toBeInTheDocument();
    expect(document.documentElement.hasAttribute("data-tour-board")).toBe(false);
    expect(document.querySelector("[data-variant]")).toBeNull();
    expect(screen.queryByRole("heading", { level: 3 })).toBeNull();
  });

  it("the window the task itself opens does not pause it", async () => {
    mountTarget(TUTORIAL_TARGETS.map);
    mountTarget(TUTORIAL_TARGETS.ownSystem, { top: 300, left: 300, width: 120, height: 120 });
    act(() => s().startTour("board"));
    act(() => s().setTourStep(2));
    const { rerender } = renderTour();
    expect(calloutTitle()).toBe(title("board", "systems"));

    // The dossier a right-click opens: a window, but nothing to answer.
    await act(async () => {
      mountWindow(false);
      await Promise.resolve();
    });
    gate = {
      need: { key: "window:dialog::Dossier", kind: "decision" },
      owes: false,
      offer: false,
      free: true,
    };
    rerender(tourTree());
    expect(screen.queryByRole("status", { name: "Tour paused" })).toBeNull();
    expect(calloutTitle()).toBe(title("board", "systems"));
    expect(document.querySelector("[data-tour-callout]")).toHaveAttribute("data-over-window");
  });
});

describe("TutorialTour - when the game needs the player", () => {
  const NEED = { key: "wait:p1:turn|t:blue", kind: "turn" as const };
  const OWN_TURN = { key: "wait:p1:turn|t:blue", kind: "turn" as const };
  const NEEDS: [string, { key: string; kind: "turn" | "decision" }][] = [
    ["a turn", OWN_TURN],
    ["a decision", { key: "wait:p1:secondary", kind: "decision" }],
    ["a window", { key: "window:dialog:secondary", kind: "decision" }],
    ["a battle", { key: "wait:p1:combat|c:26:1", kind: "decision" }],
  ];

  it.each(NEEDS)("does not offer the tour while the game needs the player: %s", (_what, need) => {
    gate = { need, offer: false, free: false };
    renderTour();
    expect(screen.queryByRole("dialog", { name: "Screen tour" })).toBeNull();
  });

  it.each(NEEDS)("pauses a running tour: %s", (_what, need) => {
    mountTarget(TUTORIAL_TARGETS.map);
    act(() => s().startTour("board"));
    const { rerender } = renderTour();
    gate = { need, offer: false, free: false };
    rerender(tourTree());
    expect(screen.getByRole("status", { name: "Tour paused" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 3 })).toBeNull();
    expect(document.documentElement.hasAttribute("data-tour-board")).toBe(false);
  });

  it("does not offer the tour while the game needs the player", () => {
    gate = { need: NEED, offer: false, free: false };
    renderTour();
    expect(screen.queryByRole("dialog", { name: "Screen tour" })).toBeNull();
  });

  it("a tour started while a decision already waits begins paused", () => {
    mountTarget(TUTORIAL_TARGETS.map);
    gate = { need: { key: "k-battle", kind: "decision" }, offer: true, free: false };
    act(() => s().startTour("board"));
    renderTour();
    expect(screen.getByRole("status", { name: "Tour paused" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 3 })).toBeNull();
  });

  it("offers the tour on the player's own untouched turn", () => {
    gate = { need: NEED, offer: true, free: true };
    renderTour();
    expect(screen.getByRole("dialog", { name: "Screen tour" })).toBeInTheDocument();
  });

  it("a new need pauses the tour: no ring, no callout, no data-tour-board, a Resume bar", async () => {
    const user = userEvent.setup();
    mountTarget(TUTORIAL_TARGETS.map);
    act(() => s().startTour("board"));
    const { rerender } = renderTour();
    expect(calloutTitle()).toBe(title("board", "map"));
    expect(document.documentElement.hasAttribute("data-tour-board")).toBe(true);

    gate = { need: NEED, offer: false, free: false };
    rerender(tourTree());
    expect(screen.getByRole("status", { name: "Tour paused" })).toHaveTextContent(
      "Tour paused: the game needs you",
    );
    expect(screen.queryByRole("heading", { level: 3 })).toBeNull();
    expect(document.documentElement.hasAttribute("data-tour-board")).toBe(false);

    await user.click(screen.getByRole("button", { name: "Resume" }));
    expect(calloutTitle()).toBe(title("board", "map"));
    // The player still owes the game an answer, so the Strategy Card table stays visible.
    expect(document.documentElement.hasAttribute("data-tour-board")).toBe(false);
  });

  it("the offer steps aside when the game needs the player", () => {
    const { rerender } = renderTour();
    expect(screen.getByRole("dialog", { name: "Screen tour" })).toBeInTheDocument();
    gate = { need: NEED, offer: false, free: false };
    rerender(tourTree());
    expect(screen.queryByRole("dialog", { name: "Screen tour" })).toBeNull();
    expect(s().tourSeenGames).toEqual([]);
  });

  it("a step that needs a turn waits for it: another chapter meanwhile, then back", async () => {
    const user = userEvent.setup();
    mountTarget(TUTORIAL_TARGETS.map);
    act(() => s().startTour("pieces"));
    act(() => s().setTourStep(3));
    const { rerender } = renderTour();
    expect(screen.getByRole("note")).toHaveTextContent("This goes on when it is your turn.");
    await user.click(screen.getByRole("button", { name: "Meanwhile: The board" }));
    expect(s().parked).toEqual({ chapter: "pieces", step: 3 });
    expect(calloutTitle()).toBe(title("board", "map"));

    // The turn starts: back to the step that waited, without pressing Resume.
    gate = { need: OWN_TURN, offer: true, free: true };
    rerender(tourTree());
    expect(calloutTitle()).toBe(title("pieces", "ships"));
    expect(screen.queryByRole("note")).toBeNull();
    expect(s().parked).toBeNull();
  });

  it("resumes by itself at the same step when the need is gone", () => {
    mountTarget(TUTORIAL_TARGETS.map);
    act(() => s().startTour("board"));
    const { rerender } = renderTour();
    act(() => s().setTourStep(2));
    expect(calloutTitle()).toBe(title("board", "systems"));

    gate = { need: { key: "k1", kind: "decision" }, offer: false, free: false };
    rerender(tourTree());
    expect(screen.getByRole("status", { name: "Tour paused" })).toBeInTheDocument();

    gate = { need: null, offer: true, free: false };
    rerender(tourTree());
    expect(calloutTitle()).toBe(title("board", "systems"));
    expect(screen.queryByRole("status", { name: "Tour paused" })).toBeNull();
  });

  it("goes on by itself when the player's own turn starts after a pause", () => {
    mountTarget(TUTORIAL_TARGETS.map);
    act(() => s().startTour("board"));
    const { rerender } = renderTour();
    // The speaker has just picked their last Strategy Card: the game waits for Next phase.
    gate = { need: { key: "wait:p1:speaker", kind: "decision" }, offer: false, free: false };
    rerender(tourTree());
    expect(screen.getByRole("status", { name: "Tour paused" })).toBeInTheDocument();
    // The action phase begins on the viewer's untouched turn: no Resume is needed.
    gate = { need: { key: "wait:p1:turn", kind: "turn" }, offer: true, free: true };
    rerender(tourTree());
    expect(screen.queryByRole("status", { name: "Tour paused" })).toBeNull();
    expect(calloutTitle()).toBe(title("board", "map"));
  });

  it("Close on the paused bar ends the tour, so a later need does not bring it back", async () => {
    const user = userEvent.setup();
    mountTarget(TUTORIAL_TARGETS.map);
    act(() => s().startTour("board"));
    const { rerender } = renderTour();
    gate = { need: NEED, offer: false, free: false };
    rerender(tourTree());
    await user.click(screen.getByRole("button", { name: "Close" }));
    expect(s().tour).toBeNull();
    gate = { need: null, offer: true, free: false };
    rerender(tourTree());
    expect(s().tour).toBeNull();
    expect(screen.queryByRole("heading", { level: 3 })).toBeNull();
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
