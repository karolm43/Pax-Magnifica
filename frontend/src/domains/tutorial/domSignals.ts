/**
 * What the tutorial reads straight from the screen (one MutationObserver):
 * - the open windows that ask the viewer (same list as the clean view),
 * - the two pieces of local state that have no store: staged landings and the cart.
 * Collapsed optional decision rows are skipped - they wait for a click, not the other way.
 */
import { useEffect, useState } from "react";
import { ASKS_VIEWER } from "@/domains/navigation/cleanView";
import { GUIDES } from "./guides";
import { TUTORIAL_ATTR, TUTORIAL_TARGETS as T, findTutorialTarget, type TutorialTargetId } from "./targets";
import { useTutorialStore } from "./tutorialStore";

export type OpenWindow = {
  key: string;
  /** The window asks the viewer for an answer (a decision), rather than just showing something. */
  asks: boolean;
};

export type DomSignals = {
  /** Windows on screen that ask the viewer for an answer (sorted, stable keys). */
  windows: OpenWindow[];
  /** Ground forces staged in the invasion panel. */
  landing: number;
  /** Units in the production cart. */
  productionCart: number;
  /** The ballot has an outcome chosen (its `data-tour-outcome`). */
  outcomeChosen: boolean;
  /** Planets picked on the ballot to pay for the votes. */
  planetsPicked: number;
  /** A trade table with the viewer has something on it. */
  tradeGiven: boolean;
  /** The Hold window is open. */
  holdOpen: boolean;
  /** Which of the `WATCHED` regions are on screen. */
  screen: TutorialTargetId[];
};

/** Regions whose coming and going tells how far the player is. */
const WATCHED: TutorialTargetId[] = [
  T.secondaryAnswer,
  T.battleRoll,
  T.battleAssign,
  T.explorationChoice,
  T.passConfirm,
];

export const LANDING_ATTR = "data-tour-landing";
export const CART_ATTR = "data-tour-cart";
export const OUTCOME_ATTR = "data-tour-outcome";
export const PICKED_ATTR = "data-tour-picked";
export const GIVEN_ATTR = "data-tour-given";

function drawn(element: HTMLElement): boolean {
  const rect = element.getBoundingClientRect();
  return rect.width > 0 && rect.height > 0;
}

/**
 * A popover the player opened by pointing at or clicking something (a card preview, a token's
 * details). It never blocks the game: an outside click closes it. Counting it would fold the
 * tour the moment a step says "read this card".
 */
/**
 * A decision frame is shown for every required choice in the game, also another player's
 * (the host sees all offers). Only what the viewer must answer, or a window the viewer
 * opened, is a need: a bare decision frame is not.
 */
const VIEWER_WINDOW =
  '[data-needs-viewer], [data-fullscreen-overlay], [data-reaction-banner], ' +
  '[role="dialog"][data-open], [role="alertdialog"][data-open], [aria-modal="true"]';

function isPopover(element: HTMLElement): boolean {
  return element.hasAttribute("data-side") && element.getAttribute("aria-modal") !== "true";
}

/** A key that stays the same while the same window stays open (a new window = a new key). */
function windowKey(element: HTMLElement): string {
  return [
    element.tagName.toLowerCase(),
    element.getAttribute("role") ?? "",
    element.getAttribute("data-window") ?? "",
    element.getAttribute("aria-label") ?? "",
  ].join(":");
}

function attributedNumber(root: ParentNode, selector: string, attribute: string): number {
  const element = root.querySelector<HTMLElement>(selector);
  const value = Number(element?.getAttribute(attribute) ?? "");
  return Number.isFinite(value) ? value : 0;
}

function attributedText(root: ParentNode, selector: string, attribute: string): string | null {
  const element = root.querySelector<HTMLElement>(selector);
  return element?.getAttribute(attribute) || null;
}

/** A window that asks the viewer to answer something (a decision), not just to look at it. */
const ASKING =
  "[data-decision-zone], [data-needs-viewer], [data-fullscreen-overlay], [data-reaction-banner]";

/** Reads the screen. Pure enough to test with a mounted subtree. */
export function readDomSignals(root: ParentNode = document): DomSignals {
  const windows: OpenWindow[] = [];
  const seen = new Set<string>();
  for (const element of root.querySelectorAll<HTMLElement>(ASKS_VIEWER)) {
    if (!drawn(element) || element.closest("[data-collapsed]") || isPopover(element)) continue;
    if (element.matches("[data-decision-zone]") && !element.matches(VIEWER_WINDOW)) continue;
    const key = windowKey(element);
    if (seen.has(key)) continue;
    seen.add(key);
    windows.push({ key, asks: element.matches(ASKING) || element.querySelector(ASKING) !== null });
  }
  windows.sort((a, b) => a.key.localeCompare(b.key));
  return {
    windows,
    landing: attributedNumber(root, `[${LANDING_ATTR}]`, LANDING_ATTR),
    productionCart: attributedNumber(root, `[${CART_ATTR}]`, CART_ATTR),
    outcomeChosen: attributedText(root, `[${OUTCOME_ATTR}]`, OUTCOME_ATTR) != null,
    planetsPicked: attributedNumber(root, `[${PICKED_ATTR}]`, PICKED_ATTR),
    tradeGiven: attributedText(root, `[${GIVEN_ATTR}]`, GIVEN_ATTR) === "1",
    holdOpen:
      root.querySelector<HTMLElement>(`[${TUTORIAL_ATTR}="${T.hold}"][data-open]`) !== null,
    screen: WATCHED.filter((id) => findTutorialTarget(id, root) !== null),
  };
}

const same = (a: DomSignals, b: DomSignals): boolean =>
  a.landing === b.landing &&
  a.productionCart === b.productionCart &&
  a.outcomeChosen === b.outcomeChosen &&
  a.planetsPicked === b.planetsPicked &&
  a.tradeGiven === b.tradeGiven &&
  a.holdOpen === b.holdOpen &&
  a.screen.join() === b.screen.join() &&
  a.windows.length === b.windows.length &&
  a.windows.every(
    (window, index) =>
      window.key === b.windows[index].key && window.asks === b.windows[index].asks,
  );

const OBSERVED_ATTRIBUTES = [
  "data-open",
  "data-collapsed",
  "data-decision-zone",
  "data-needs-viewer",
  "data-fullscreen-overlay",
  "data-reaction-banner",
  "aria-modal",
  "aria-label",
  "data-window",
  TUTORIAL_ATTR,
  LANDING_ATTR,
  CART_ATTR,
  OUTCOME_ATTR,
  PICKED_ATTR,
  GIVEN_ATTR,
];

type Listener = (signals: DomSignals) => void;

/**
 * What the tutorial reads while it has nothing on screen and nobody asked it anything: no read
 * at all (not even the first one), and no observer. A guide that appears later starts the watch.
 */
const QUIET: DomSignals = {
  windows: [],
  landing: 0,
  productionCart: 0,
  outcomeChosen: false,
  planetsPicked: 0,
  tradeGiven: false,
  holdOpen: false,
  screen: [],
};

type ScreenState = ReturnType<typeof useTutorialStore.getState>;

/**
 * Whether anything of the tutorial is on screen or may come on screen: the tour (running,
 * offered or parked), a guide asked for ("Show me"), the coach / How to play window, an unseen
 * live guide. Tips turned off, every guide seen and nothing open: nothing reads the screen.
 */
function wantsScreen(state: ScreenState): boolean {
  if (state.tour !== null || state.tourOffered || state.tourShown || state.tourPaused) return true;
  if (state.parked !== null || state.asked !== null || state.pulseTargets.length > 0) return true;
  if (state.chapter !== null || state.coachOpen) return true;
  if (state.tipsDisabled) return false;
  return GUIDES.some((guide) => !state.seenTips.includes(guide.id));
}

/**
 * ONE observer for every user of `useDomSignals` (the tour, the game need, the live guide):
 * opened by the first subscriber and disconnected when the last one leaves. Every user gets
 * the same snapshot, so they can never disagree about what is on screen.
 *
 * A burst of changes (the battle window drawing a volley, a panel opening) costs ONE read of the
 * page: mutations only ask for it, and the read happens in the frame's animation callback. While
 * the tutorial has nothing to show the observer is not even attached (`wantsScreen`).
 */
const listeners = new Set<Listener>();
let teardown: (() => void) | null = null;
let unsubscribeStore: (() => void) | null = null;
let latest: DomSignals | null = null;
let frame = 0;

function publish(): void {
  const next = readDomSignals();
  if (latest && same(latest, next)) return;
  latest = next;
  for (const listener of listeners) listener(next);
}

/** One reading at most per frame, wherever the changes came from. */
function schedule(): void {
  if (frame) return;
  frame = requestAnimationFrame(() => {
    frame = 0;
    publish();
  });
}

function watch(): void {
  if (teardown) return;
  latest = readDomSignals();
  const observer = new MutationObserver(schedule);
  observer.observe(document.body, {
    childList: true,
    subtree: true,
    attributes: true,
    attributeFilter: OBSERVED_ATTRIBUTES,
  });
  teardown = () => observer.disconnect();
  for (const listener of listeners) listener(latest);
}

function unwatch(): void {
  if (frame) cancelAnimationFrame(frame);
  frame = 0;
  teardown?.();
  teardown = null;
  latest = null;
}

function followStore(): void {
  unsubscribeStore ??= useTutorialStore.subscribe((state, previous) => {
    const wanted = wantsScreen(state);
    if (wanted === wantsScreen(previous)) return;
    if (wanted && listeners.size > 0) watch();
    else unwatch();
  });
}

function subscribe(listener: Listener): () => void {
  listeners.add(listener);
  followStore();
  if (!teardown && wantsScreen(useTutorialStore.getState())) watch();
  listener(latest ?? QUIET);
  return () => {
    listeners.delete(listener);
    if (listeners.size > 0) return;
    unwatch();
    unsubscribeStore?.();
    unsubscribeStore = null;
  };
}

/** Live screen signals for the tour gate, the guide world and the tour itself. */
export function useDomSignals(): DomSignals {
  const [signals, setSignals] = useState<DomSignals>(() =>
    wantsScreen(useTutorialStore.getState()) ? readDomSignals() : QUIET,
  );
  useEffect(() => subscribe(setSignals), []);
  return signals;
}
