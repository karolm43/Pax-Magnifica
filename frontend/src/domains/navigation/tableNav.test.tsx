import { fireEvent, render, renderHook, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AreaButton } from "@/domains/map/components/PlayerStatsArea";
import { useKeyboardShortcuts } from "@/hooks/useKeyboardShortcuts";
import { useCleanViewStore } from "./cleanView";
import { SeatBar } from "./SeatBar";
import {
  AREAS_SCROLLER_ATTR,
  JUMP_OBJECTIVES_ATTR,
  SEAT_BAR_HEIGHT,
  TABLE_SCROLLER_ATTR,
  backToMap,
  jumpToArea,
  setTableView,
  stepArea,
  useTableNav,
} from "./tableNav";

const mocks = vi.hoisted(() => ({ reduced: false }));
vi.mock("@/shared/motion/motionPolicy", async (original) => ({
  ...(await original<object>()),
  prefersReducedMotion: () => mocks.reduced,
}));
vi.mock("@/state/useGameContext", async (original) => ({
  ...(await original<object>()),
  useGameData: () => ({
    playerData: [
      { faction: "sol", color: "red", displayName: "Sol", totalVps: 3, active: true },
      { faction: "winnu", color: "green", displayName: "Winnu", totalVps: 5 },
    ],
  }),
}));

const scrollTo = vi.fn<(options: ScrollToOptions) => void>();
const sideways = vi.fn<(options: ScrollToOptions) => void>();
const lastTop = () => scrollTo.mock.lastCall?.[0];

/** A table whose rows lie at 2000 (sol) and 2200 (winnu), the objectives at 1500. */
function Table() {
  return (
    <>
      <div {...{ [TABLE_SCROLLER_ATTR]: "" }} data-testid="scroller">
        <i data-search-key="faction:sol" data-search-scope="map-tile" />
        <section {...{ [JUMP_OBJECTIVES_ATTR]: "" }} data-y="1500" />
        <div {...{ [AREAS_SCROLLER_ATTR]: "" }} data-testid="areas">
          <div data-search-key="faction:sol" data-y="2000" />
          <div data-search-key="faction:winnu" data-y="2200" />
        </div>
      </div>
      <SeatBar />
      <input aria-label="Chat message" />
    </>
  );
}

function Keys() {
  const nothing = () => {};
  useKeyboardShortcuts({
    toggleOverlays: nothing,
    toggleTechSkipsMode: nothing,
    toggleAttachmentsMode: nothing,
    togglePlanetTypesMode: nothing,
    togglePdsMode: nothing,
    openShortcutsHelp: nothing,
    handleZoomIn: nothing,
    handleZoomOut: nothing,
  });
  return null;
}

const digit = (n: number) => fireEvent.keyDown(document.body, { key: String(n), code: `Digit${n}` });

beforeEach(() => {
  mocks.reduced = false;
  scrollTo.mockClear();
  sideways.mockClear();
  useTableNav.setState({ view: "board", spot: null, boardPlace: null });
  useCleanViewStore.setState({ clean: false });
  vi.spyOn(Element.prototype, "getClientRects").mockReturnValue([{}] as unknown as DOMRectList);
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
    return { top: Number((this as HTMLElement).dataset.y ?? 0) } as DOMRect;
  });
});

function setup() {
  render(
    <>
      <Keys />
      <Table />
    </>,
  );
  const scroller = screen.getByTestId("scroller");
  scroller.scrollTo = scrollTo as unknown as typeof scroller.scrollTo;
  screen.getByTestId("areas").scrollTo = sideways as unknown as typeof scroller.scrollTo;
  scroller.scrollLeft = 40;
  scroller.scrollTop = 100;
}

describe("tableNav", () => {
  it("puts the row right under the seat bar with its left edge visible; the second call returns", () => {
    setup();
    jumpToArea("winnu");
    expect(lastTop()).toEqual({ top: 100 + 2200 - SEAT_BAR_HEIGHT - 8, behavior: "smooth" });
    expect(sideways).toHaveBeenLastCalledWith({ left: 0, behavior: "smooth" });
    setTableView("areas");
    jumpToArea("winnu");
    expect(lastTop()).toEqual({ left: 40, top: 100, behavior: "smooth" });
    expect(useTableNav.getState().spot).toBeNull();
  });

  it("remembers the place on the board across several areas, and forgets it on the way by hand", () => {
    setup();
    jumpToArea("sol");
    setTableView("areas");
    screen.getByTestId("scroller").scrollTop = 1938;
    stepArea(["sol", "winnu"], 1);
    expect(useTableNav.getState().spot).toEqual({ area: "winnu" });
    stepArea(["sol", "winnu"], 1);
    expect(useTableNav.getState().spot).toEqual({ area: "sol" });
    backToMap();
    expect(lastTop()).toMatchObject({ left: 40, top: 100 });

    jumpToArea("sol");
    setTableView("areas");
    setTableView("board");
    jumpToArea("sol");
    expect(useTableNav.getState().spot).toEqual({ area: "sol" });
  });

  it("reduced motion: jumps are instant", () => {
    mocks.reduced = true;
    setup();
    jumpToArea("sol");
    expect(lastTop()).toMatchObject({ behavior: "auto" });
    backToMap();
    expect(lastTop()).toMatchObject({ behavior: "auto" });
  });

  it("the keys: a digit there and back, G for the objectives, B for the map", () => {
    setup();
    digit(2);
    expect(useTableNav.getState().spot).toEqual({ area: "winnu" });
    digit(2);
    expect(useTableNav.getState().spot).toBeNull();
    fireEvent.keyDown(document.body, { key: "g" });
    expect(useTableNav.getState().spot).toEqual({ objectives: true });
    fireEvent.keyDown(document.body, { key: "b" });
    expect(useTableNav.getState().spot).toBeNull();
  });

  it("H toggles the clean view, but not while typing", () => {
    setup();
    fireEvent.keyDown(screen.getByRole("textbox", { name: "Chat message" }), { key: "h" });
    expect(useCleanViewStore.getState().clean).toBe(false);
    fireEvent.keyDown(document.body, { key: "h" });
    expect(useCleanViewStore.getState().clean).toBe(true);
    fireEvent.keyDown(document.body, { key: "h" });
    expect(useCleanViewStore.getState().clean).toBe(false);
  });
});

describe("SeatBar", () => {
  it("shows every seat with its points, marks the current one and leads back", () => {
    setup();
    const winnu = screen.getByRole("button", { name: "Winnu, 5 VP" });
    expect(screen.getByRole("button", { name: "Sol, 3 VP, active" })).not.toHaveAttribute("aria-current");
    fireEvent.click(winnu);
    expect(winnu).toHaveAttribute("aria-current", "true");
    fireEvent.click(screen.getByRole("button", { name: /Objectives/ }));
    expect(winnu).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("button", { name: /Objectives/ })).toHaveAttribute("aria-current", "true");
    fireEvent.click(screen.getByRole("button", { name: /Back to map/ }));
    expect(lastTop()).toMatchObject({ left: 40, top: 100 });
  });
});

describe("the name hex on the board", () => {
  const at = (x: number, y: number) => ({ clientX: x, clientY: y, buttons: 1, detail: 1 });
  /** jsdom has no PointerEvent: a mouse event under its name carries the coordinates. */
  const pointer = (type: "pointerdown" | "pointermove", x: number, y: number) =>
    fireEvent(
      screen.getByRole("button", { name: "Go to Sol's player area" }),
      new MouseEvent(type, { bubbles: true, ...at(x, y) }),
    );

  it("goes to the area on a click and on Enter, and stays put when the map was panned", () => {
    setup();
    render(<AreaButton faction="sol" name="Sol" color="red" />);
    const hex = screen.getByRole("button", { name: "Go to Sol's player area" });
    const spot = () => useTableNav.getState().spot;

    // A pan that ends where it began is still a pan.
    pointer("pointerdown", 100, 100);
    pointer("pointermove", 160, 100);
    pointer("pointermove", 100, 100);
    fireEvent.click(hex, at(100, 100));
    expect(spot()).toBeNull();

    pointer("pointerdown", 100, 100);
    fireEvent.click(hex, at(102, 101));
    expect(spot()).toEqual({ area: "sol" });

    backToMap();
    fireEvent.click(hex, { detail: 0 });
    expect(spot()).toEqual({ area: "sol" });
  });
});

describe("setTableView", () => {
  it("does not notify when nothing changed", () => {
    const { result } = renderHook(() => useTableNav((s) => s.view));
    setTableView("board");
    expect(result.current).toBe("board");
  });
});
