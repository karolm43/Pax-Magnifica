import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, renderHook, waitFor } from "@testing-library/react";
import {
  CART_ATTR,
  GIVEN_ATTR,
  LANDING_ATTR,
  OUTCOME_ATTR,
  PICKED_ATTR,
  readDomSignals,
  useDomSignals,
} from "./domSignals";
import { GUIDES } from "./guides";
import { useTutorialStore } from "./tutorialStore";
import { ASKS_VIEWER } from "@/domains/navigation/cleanView";

function mount(attributes: Record<string, string>, parent: HTMLElement = document.body) {
  const node = document.createElement("div");
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.getBoundingClientRect = () =>
    ({ top: 10, left: 10, width: 100, height: 40, right: 110, bottom: 50, x: 10, y: 10 }) as DOMRect;
  parent.appendChild(node);
  return node;
}

afterEach(() => {
  document.body.innerHTML = "";
});

/** The tutorial on (a live guide may come), nothing open: the screen is watched. */
function tutorialOn() {
  useTutorialStore.setState({
    tipsDisabled: false,
    coachOpen: true,
    chapter: null,
    tour: null,
    tourOffered: false,
    tourShown: false,
    tourPaused: false,
    parked: null,
    asked: null,
    pulseTarget: null,
    pulseTargets: [],
    seenTips: [],
  });
}

describe("readDomSignals", () => {
  it("lists open windows with stable keys, ignoring collapsed and hidden rows", () => {
    mount({ role: "dialog", "data-open": "", "aria-label": "Secondary" });
    const collapsed = mount({ "data-collapsed": "" });
    mount({ "data-decision-zone": "", "aria-label": "Optional" }, collapsed);
    // Zero-sized: not on screen.
    const hidden = document.createElement("div");
    hidden.setAttribute("data-fullscreen-overlay", "");
    document.body.appendChild(hidden);

    const signals = readDomSignals();
    expect(signals.windows).toHaveLength(1);
    expect(signals.windows[0].key).toContain("Secondary");
  });

  it("ignores a decision frame that is another player's, but counts the viewer's own", () => {
    mount({ "data-decision-zone": "", "aria-label": "Decision: The Tribunii" });
    mount({ "data-decision-zone": "", "data-needs-viewer": "", "aria-label": "Mine" });

    const signals = readDomSignals();
    expect(signals.windows).toHaveLength(1);
    expect(signals.windows[0].key).toContain("Mine");
  });

  it("ignores a popover the player opened by reading (a card preview), but not a modal", () => {
    mount({ role: "dialog", "data-open": "", "data-side": "top", "aria-label": "Card" });
    mount({ role: "dialog", "data-open": "", "aria-label": "Secondary", "aria-modal": "true" });

    const signals = readDomSignals();
    expect(signals.windows).toHaveLength(1);
    expect(signals.windows[0].key).toContain("Secondary");
  });

  it("reads the staged landings and the production cart", () => {
    mount({ [LANDING_ATTR]: "3" });
    mount({ [CART_ATTR]: "2" });
    expect(readDomSignals()).toMatchObject({ landing: 3, productionCart: 2 });
  });

  it("is zero when neither panel is open", () => {
    expect(readDomSignals()).toMatchObject({ landing: 0, productionCart: 0, windows: [] });
  });

  it("reads the ballot, the trade table and the Hold window", () => {
    mount({ [OUTCOME_ATTR]: "for", [PICKED_ATTR]: "2" });
    mount({ [GIVEN_ATTR]: "1" });
    expect(readDomSignals()).toMatchObject({
      outcomeChosen: true,
      planetsPicked: 2,
      tradeGiven: true,
      holdOpen: false,
    });

    document.body.innerHTML = "";
    // Hold is the hand's own button: its `data-open` is the panel.
    mount({ "data-tutorial-id": "hold", "data-open": "" });
    expect(readDomSignals()).toMatchObject({ holdOpen: true });
    mount({ [OUTCOME_ATTR]: "" });
    expect(readDomSignals().outcomeChosen).toBe(false);
  });

  it("tells a window that asks for an answer from one the player only opened", () => {
    mount({ role: "dialog", "data-open": "", "aria-modal": "true", "aria-label": "Dossier" });
    const dialog = mount({ role: "dialog", "data-open": "", "aria-modal": "true", "aria-label": "Secondary" });
    const zone = document.createElement("div");
    zone.setAttribute("data-decision-zone", "");
    dialog.appendChild(zone);

    const byLabel = Object.fromEntries(
      readDomSignals().windows.map((window) => [window.key, window.asks]),
    );
    expect(byLabel["div:dialog::Dossier"]).toBe(false);
    expect(byLabel["div:dialog::Secondary"]).toBe(true);
  });
});

describe("useDomSignals", () => {
  beforeEach(tutorialOn);

  it("shares one observer between its users and disconnects it with the last one", async () => {
    const observe = vi.spyOn(MutationObserver.prototype, "observe");
    const first = renderHook(() => useDomSignals());
    const second = renderHook(() => useDomSignals());

    // Only one observer watches the body, however many hooks read it.
    const onBody = () =>
      observe.mock.calls.filter(([target]) => target === document.body).length;
    expect(onBody()).toBe(1);
    const attached = observe.mock.calls.findIndex(([target]) => target === document.body);
    const observer = observe.mock.contexts[attached] as MutationObserver;
    const disconnect = vi.spyOn(observer, "disconnect");

    mount({ role: "dialog", "data-open": "", "aria-modal": "true", "aria-label": "Secondary" });
    // A burst of changes is read in the frame's animation callback.
    await waitFor(() => expect(first.result.current.windows).toHaveLength(1));
    // The other user sees the same screen, from the same observer.
    expect(second.result.current.windows).toHaveLength(1);
    expect(onBody()).toBe(1);

    first.unmount();
    expect(disconnect).not.toHaveBeenCalled();
    second.unmount();
    expect(disconnect).toHaveBeenCalledTimes(1);
    observe.mockRestore();
  });

  it("reads the page once per frame, however many changes arrive together", async () => {
    useTutorialStore.setState({ coachOpen: false, tipsDisabled: true, seenTips: [], asked: { id: GUIDES[0].id, at: 1 } });
    const read = vi.spyOn(document, "querySelectorAll");
    const scans = () => read.mock.calls.filter(([selector]) => selector === ASKS_VIEWER).length;
    renderHook(() => useDomSignals());
    await waitFor(() => expect(scans()).toBeGreaterThan(0));
    const before = scans();

    // Five windows appear in one burst: five mutation records, one read.
    for (let i = 0; i < 5; i += 1) {
      mount({ role: "dialog", "data-open": "", "aria-modal": "true", "aria-label": `W${i}` });
    }
    await waitFor(() => expect(scans()).toBeGreaterThan(before));
    expect(scans() - before).toBe(1);
    read.mockRestore();
  });

  it("does not read the page while the tutorial has nothing to show", async () => {
    useTutorialStore.setState({
      coachOpen: false,
      chapter: null,
      tipsDisabled: true,
      seenTips: GUIDES.map((guide) => guide.id),
      asked: null,
      pulseTargets: [],
      tour: null,
      tourOffered: false,
      tourShown: false,
      tourPaused: false,
      parked: null,
    });
    const read = vi.spyOn(document, "querySelectorAll");
    const observe = vi.spyOn(MutationObserver.prototype, "observe");
    const { result } = renderHook(() => useDomSignals());
    expect(read).not.toHaveBeenCalled();
    expect(observe).not.toHaveBeenCalled();

    mount({ role: "dialog", "data-open": "", "aria-modal": "true", "aria-label": "Secondary" });
    await new Promise((resolve) => requestAnimationFrame(() => resolve(null)));
    expect(read).not.toHaveBeenCalled();
    expect(result.current.windows).toHaveLength(0);
    read.mockRestore();
    observe.mockRestore();
  });

  it("starts watching the moment a guide is asked for, though the tips are off", async () => {
    useTutorialStore.setState({
      coachOpen: false,
      tipsDisabled: true,
      seenTips: GUIDES.map((guide) => guide.id),
      asked: null,
      pulseTargets: [],
    });
    const { result } = renderHook(() => useDomSignals());
    expect(result.current.windows).toHaveLength(0);

    // "Show me" in the How to play window: the asked guide needs the screen even with tips off.
    act(() => useTutorialStore.setState({ asked: { id: GUIDES[0].id, at: 1 } }));
    mount({ role: "dialog", "data-open": "", "aria-modal": "true", "aria-label": "Secondary" });
    await waitFor(() => expect(result.current.windows).toHaveLength(1));
  });
});
