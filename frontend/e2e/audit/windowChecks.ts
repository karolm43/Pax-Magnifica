/*
 * T-0443 — pure geometry verdicts for the window sweep (`windows.audit.ts`).
 *
 * The browser half of the sweep (`inspectWindows`) can only collect plain facts (rects and
 * probe hits): a function passed to `page.evaluate` is serialised without its closures, so it
 * cannot import anything. It returns those facts, and the three layout checks added by T-0443
 * are judged here, in Node, where they are unit-testable:
 *
 * - `banner-top-slot`: a visible reaction / held-play banner sits at or above
 *   `--map-viewport-top + 40px` (the fixed top slot of the 2026-12-09 layout rule) and nothing
 *   covers it at its centre or at its buttons — except a banner portaled into a window's offered
 *   row (`data-in-row`, the Council status row), whose position is that row's, not the slot's;
 * - `stacked`: a decision dialog sits below another decision dialog and its header is still
 *   visible (it should have been minimised to a pill) — a full-screen overlay below a modal is
 *   normal and exempt (only the Decisions panel collapses);
 * - `no-clipped-button`: every enabled button inside a decision window lies fully inside the
 *   box its clipping ancestors leave visible, or the ancestor that actually clips the cut edge
 *   scrolls on that axis far enough to reveal it;
 * - `centred` (T-0523): a centred scene panel / dialog sits within tolerance of the free
 *   area's centre on each axis it does not fill.
 *
 * T-0668 adds three alignment findings (warnings, never failing the run):
 * - `row-misalignment`: direct children of a flex/grid row whose text/icon boxes are not on
 *   one vertical centre line (row `align-items: center`, tolerance 2 px) or whose first-line
 *   baselines differ (tolerance 2 px otherwise);
 * - `side-inset`: buttons, chips, notices and dialog headers whose content box insets
 *   (border + padding included) differ left vs right by more than 4 px, unless a meaningful
 *   asymmetric element (close button, icon column) explains it;
 * - `banner-width`: elements meant full width (`data-audit-band` or a role=status/alert band
 *   inside a full-viewport fixed layer) covering less than 95 % of the map viewport width.
 */

import {
  DECISION_MAY_COVER,
  EXCLUSIVE_SLOT_PAIRS,
  WINDOW_SLOTS,
} from "../../src/shared/layout/windowSlots";

export type RectLike = { x: number; y: number; width: number; height: number };

/** Rect tolerance in px, matching `EPS` in `inspectWindows`. */
export const GEOMETRY_EPS_PX = 1.5;

/** How far below `--map-viewport-top` a banner may start and still own the top slot (T-0443 §1). */
export const BANNER_TOP_TOLERANCE_PX = 40;

/** True when `inner` lies fully inside `outer` (sub-pixel slack allowed). */
export function isRectInside(inner: RectLike, outer: RectLike, eps = GEOMETRY_EPS_PX): boolean {
  return (
    inner.x >= outer.x - eps &&
    inner.y >= outer.y - eps &&
    inner.x + inner.width <= outer.x + outer.width + eps &&
    inner.y + inner.height <= outer.y + outer.height + eps
  );
}

/** True when the two rects share at least a sliver of area (sub-pixel overlaps do not count). */
export function rectsIntersect(a: RectLike, b: RectLike, eps = GEOMETRY_EPS_PX): boolean {
  return (
    a.x < b.x + b.width - eps &&
    b.x < a.x + a.width - eps &&
    a.y < b.y + b.height - eps &&
    b.y < a.y + a.height - eps
  );
}

/**
 * Parses a computed `top` in px (`"114px"`). Anything unresolved — `"auto"` (an undefined custom
 * property invalidates the declaration), an empty string, a leftover `calc(...)` — yields `null`,
 * so the caller reports "could not resolve" instead of silently treating the slot top as 0px
 * (T-0443 review).
 */
export function parseViewportTopPx(cssTop: string | null | undefined): number | null {
  if (cssTop === null || cssTop === undefined) return null;
  const trimmed = cssTop.trim();
  if (!trimmed.endsWith("px")) return null;
  const value = Number.parseFloat(trimmed);
  return Number.isFinite(value) ? value : null;
}

/**
 * Selector for a reaction / held-play window marker (T-0434). The banner shares one fixed top
 * slot: when only one window is live the frame is named after it and holds its row; when both are
 * live the frame is named after both ("Sabotage and reaction windows") and each row keeps its own
 * label. Matching the frame OR its row keeps the single-window case working and finds the window
 * on combined keys. Labels are fixed constants ("Sabotage window", "Reaction window").
 */
export function reactionBannerMarker(label: string): string {
  const quoted = `'${label}'`;
  return `[data-reaction-banner][aria-label=${quoted}], [data-reaction-banner] [data-reaction-row][aria-label=${quoted}]`;
}

/* ------------------------------------------------- primary surface marker (T-0748) ------------ */

/** What a key's primary surface must show: a root selector and, when needed, a text it contains. */
export type Marker = { selector: string; text: string | null };

/**
 * The marker a key's PRIMARY surface must show, mirroring `_primary_surface` in
 * `tests/engine/fuzz.py`. `null` = the surface has no single stable root marker (a family of
 * panels), so only the presence of a decision window is asserted. Shared by the audit sweep
 * (`windows.audit.ts`) and the visual baselines (`../visual/windows.visual.ts`).
 */
export function markerFor(segment: string): Marker | null {
  const [field, value = ""] = segment.split("=");
  switch (field) {
    case "setup":
      return { selector: "[role='dialog'][aria-label='Game setup']", text: null };
    case "heldPlay":
      return { selector: reactionBannerMarker("Sabotage window"), text: null };
    case "reactionPause":
      return { selector: reactionBannerMarker("Reaction window"), text: null };
    case "activeCombat":
      return { selector: "[data-fullscreen-overlay][aria-label*='combat:']", text: null };
    case "activeInvasion":
      return { selector: "[data-fullscreen-overlay][aria-label^='Invasion of ']", text: null };
    case "activeExploration":
      return { selector: "[data-fullscreen-overlay][aria-label^='Exploration of ']", text: null };
    case "productionGrant":
    case "tacticalStep":
      // T-0641: production mounts the action-panel frame: a granted production is the
      // "Production in ..." aside, tactical production lives inside the "Tactical action"
      // panel; both carry data-production while production is taking input.
      return {
        selector:
          "[data-production][aria-label^='Production in '], [aria-label='Tactical action'] [data-production]",
        text: null,
      };
    case "status":
      return { selector: "[data-phase-window][aria-label='Status phase']", text: null };
    case "agendaPhase":
      return { selector: "[role='dialog'][aria-label^='Galactic Council']", text: null };
    case "thundersEdge":
      return {
        selector:
          "[role='dialog'][aria-label='Ingress tokens'], [role='dialog'][aria-label=\"Thunder's Edge\"]",
        text: null,
      };
    case "transactionTables":
      return { selector: "[data-decision-zone][aria-label^='Trading table']", text: null };
    case "phase":
      return { selector: "[aria-label='Strategy phase'] [data-decision-zone]", text: null };
    case "pendingStrategy":
      return { selector: "[data-phase-window], [role='dialog']", text: null };
    case "pendingWindow":
      switch (value) {
        case "STRATEGY_SECONDARY":
          return { selector: "[role='dialog']", text: "secondary" };
        case "CAPACITY":
          return { selector: "[role='dialog']", text: "capacity" };
        case "FLEET_POOL":
          return { selector: "[role='dialog']", text: "fleet pool" };
        case "SPACE_CANNON":
          return {
            selector:
              "[role='dialog'], [data-fullscreen-overlay], [data-decision-zone], [aria-label='Tactical action'], [aria-label='Space Cannon response']",
            text: "space cannon",
          };
        case "COMBAT_ASSIGN_HITS":
        case "COMBAT_RETREAT":
          return { selector: "[data-fullscreen-overlay][aria-label*='combat:']", text: null };
        default:
          return null; // REACTION: a timing-window panel with no root marker of its own
      }
    case "pendingOffers":
      return null; // offer classes render inside the Decisions column or the research window
    default:
      return null;
  }
}

/** `_primary_surface` priority order from tests/engine/fuzz.py, used to pick the primary segment. */
export const PRIORITY = [
  "setup",
  "heldPlay",
  "reactionPause",
  "productionGrant",
  "pendingWindow",
  "pendingOffers",
  "activeCombat",
  "activeExploration",
  "activeInvasion",
  "pendingStrategy",
  "tacticalStep",
  "status",
  "agendaPhase",
  "thundersEdge",
  "transactionTables",
  "phase",
];

export function primarySegment(key: string): string | null {
  const segments = key.split("|");
  for (const field of PRIORITY) {
    const found = segments.find((segment) => segment.split("=")[0] === field);
    if (found) return found;
  }
  return segments[0] ?? null;
}

export type BannerTopSlotInput = {
  /** The banner's `getBoundingClientRect().top`. */
  top: number;
  /** Resolved `--map-viewport-top` in px, or `null` when it could not be measured. */
  viewportTopPx: number | null;
  /** Portaled into a window's offered row (`data-in-row`): position exempt, cover still checked. */
  inRow: boolean;
  /** `elementFromPoint` hits on top of the banner (centre or a button), already labelled. */
  coveringHits: string[];
};

/**
 * `banner-top-slot`: the top is at or above `--map-viewport-top + 40px` — at the slot itself
 * (`+8px` in CSS) or higher inside a full-screen window's own title row — as long as it is not
 * floating down the map — and nothing covers the banner at its centre or at its buttons. A
 * banner in a window's offered row (`inRow`) is exempt from the position test (its place is the
 * row's, e.g. the Council status row near the bottom of that window) but not from being covered.
 */
export function evaluateBannerTopSlot(input: BannerTopSlotInput): { ok: boolean; detail: string } {
  const { top, viewportTopPx, inRow, coveringHits } = input;
  if (inRow) {
    if (coveringHits.length > 0) {
      return { ok: false, detail: `in-row banner covered — ${coveringHits.join("; ")}` };
    }
    return {
      ok: true,
      detail: `in-row banner at top ${Math.round(top)}px (position exempt, portaled into a window's row), uncovered`,
    };
  }
  if (viewportTopPx === null || !Number.isFinite(viewportTopPx)) {
    return { ok: false, detail: `could not resolve --map-viewport-top (banner top ${top}px)` };
  }
  const limit = viewportTopPx + BANNER_TOP_TOLERANCE_PX;
  const inSlot = top <= limit + GEOMETRY_EPS_PX;
  if (!inSlot) {
    return {
      ok: false,
      detail: `banner top ${Math.round(top)}px is below the top slot (--map-viewport-top ${Math.round(viewportTopPx)}px + ${BANNER_TOP_TOLERANCE_PX}px)`,
    };
  }
  if (coveringHits.length > 0) {
    return { ok: false, detail: `covered — ${coveringHits.join("; ")}` };
  }
  return {
    ok: true,
    detail: `top ${Math.round(top)}px within the slot (<= ${Math.round(viewportTopPx)}px + ${BANNER_TOP_TOLERANCE_PX}px), uncovered`,
  };
}

/* ------------------------------------------------------------ Window slots (T-0741) ----------- */

/** One `[data-window-slot]` box, in layout px (T-0703 UI scale divided out). */
export type SlotBoxFact = { slot: string; rect: RectLike };

/** Raw facts collected from `/dev/slots` in the browser; every verdict is judged in Node. */
export type SlotPageFacts = {
  /** Layout viewport size (client px / UI scale). */
  viewport: { width: number; height: number };
  /** Computed `top` of probes resolving the CSS custom properties (layout px strings). */
  viewportTopCss: string | null;
  bannerSlotCss: string | null;
  handDockClearCss: string | null;
  activityWCss: string | null;
  decisionMinCss: string | null;
  slotEdgeCss: string | null;
  centreEndCss: string | null;
  /**
   * Width of the floating decision frame (`[data-floating]`, layout px). The slot marker sits
   * inside the modal's 1px border, so the marker box itself is `--slot-decision-min - 2`; the
   * frame is the window box the minimum applies to.
   */
  decisionFrameWidth: number | null;
  boxes: SlotBoxFact[];
};

export type SlotLayoutFailure = {
  viewport: string;
  query: string;
  slots: string[];
  rule: string;
  detail: string;
};

export type SlotLayoutVerdict = {
  failures: SlotLayoutFailure[];
  decisionMinEdgeClamped: boolean;
};

/**
 * The only viewport/query combos whose decision window may use the viewport edge-clamp
 * exception: at 1280x720 with the Activity rail open the available width
 * (`--slot-centre-end - --slot-edge`) is below `--slot-decision-min` 720 px, so the decision
 * window takes all the room the edge leaves. Any other combo clamping - or one of these
 * stopping - is a drift failure (see `evaluateDecisionEdgeClampDrift`).
 */
export const EXPECTED_DECISION_MIN_EDGE_CLAMP: readonly string[] = [
  "1280x720 /dev/slots?activity=1",
  "1280x720 /dev/slots?banner=1&activity=1",
];

export type DecisionEdgeClampDrift = {
  /** The viewport label, e.g. `1280x720`. */
  viewport: string;
  /** The query path, e.g. `/dev/slots?activity=1`. */
  query: string;
  /** `unexpected`: this combo clamped but is not expected to; `missing`: an expected combo did not. */
  kind: "unexpected" | "missing";
  detail: string;
};

function splitCombo(combo: string): { viewport: string; query: string } {
  const space = combo.indexOf(" ");
  if (space < 0) return { viewport: "", query: combo };
  return { viewport: combo.slice(0, space), query: combo.slice(space + 1) };
}

/**
 * `decision-edge-clamp-drift` (T-0741): the combos that used the decision-minimum viewport
 * edge-clamp exception must equal the expected set exactly - a new combo silently clamping,
 * or an expected combo stopping, is a layout drift worth a gate failure (not just an expect).
 * Comparison is set-based, so collection order does not matter. One entry per drifted combo.
 */
export function evaluateDecisionEdgeClampDrift(
  actual: readonly string[],
  expected: readonly string[] = EXPECTED_DECISION_MIN_EDGE_CLAMP,
): { ok: boolean; drifted: DecisionEdgeClampDrift[] } {
  const actualSet = new Set(actual);
  const expectedSet = new Set(expected);
  const drifted: DecisionEdgeClampDrift[] = [];
  for (const combo of actualSet) {
    if (expectedSet.has(combo)) continue;
    const { viewport, query } = splitCombo(combo);
    drifted.push({
      viewport,
      query,
      kind: "unexpected",
      detail: `${combo} used the decision-minimum viewport edge-clamp exception but is not in the expected set (${[...expectedSet].join(", ")})`,
    });
  }
  for (const combo of expectedSet) {
    if (actualSet.has(combo)) continue;
    const { viewport, query } = splitCombo(combo);
    drifted.push({
      viewport,
      query,
      kind: "missing",
      detail: `expected ${combo} to use the decision-minimum viewport edge-clamp exception, but it did not`,
    });
  }
  return { ok: drifted.length === 0, drifted };
}

const KNOWN_SLOTS: ReadonlySet<string> = new Set<string>(WINDOW_SLOTS);
const DECISION_COVER_SET: ReadonlySet<string> = new Set<string>(DECISION_MAY_COVER);
const EXCLUSIVE_PAIRS: ReadonlySet<string> = new Set<string>(
  EXCLUSIVE_SLOT_PAIRS.map(([a, b]) => (a < b ? `${a}|${b}` : `${b}|${a}`)),
);

/** Pairs allowed to overlap: EXCLUSIVE_SLOT_PAIRS, plus `decision` over DECISION_MAY_COVER. */
function isAllowedIntersection(a: string, b: string): boolean {
  if (EXCLUSIVE_PAIRS.has(a < b ? `${a}|${b}` : `${b}|${a}`)) return true;
  if (a === "decision" && DECISION_COVER_SET.has(b)) return true;
  if (b === "decision" && DECISION_COVER_SET.has(a)) return true;
  return false;
}

function roundPx(value: number): number {
  return Math.round(value * 10) / 10;
}

function formatRect(rect: RectLike): string {
  return `x=${roundPx(rect.x)} y=${roundPx(rect.y)} w=${roundPx(rect.width)} h=${roundPx(rect.height)}`;
}

/**
 * Judge one `/dev/slots` viewport + query measurement against the slot rules:
 *
 *   (a) every slot box is inside the viewport;
 *   (b) its top is at or below `max(--map-viewport-top, --banner-slot-h)`;
 *   (c) its bottom is at or above the hand-dock clearance (`--hand-dock-clear` from the bottom);
 *   (d) two boxes intersect only when the pair is in EXCLUSIVE_SLOT_PAIRS or is the `decision`
 *       box over a slot of DECISION_MAY_COVER (both lists are read from windowSlots.ts);
 *   (e) with the Activity rail open no slot's right edge goes under the rail (`--activity-w`,
 *       which must resolve to a positive px value while the rail is open);
 *   (f) the `decision` window keeps its `--slot-decision-min` width unless the viewport edge
 *       clamp wins (no room from the left edge to the right column even at the edge:
 *       `--slot-centre-end - --slot-edge < --slot-decision-min`); an edge-clamped decision box
 *       must still fill the available width.
 *
 * Also every WINDOW_SLOTS id renders exactly one box and no unknown slot renders. A failure
 * names the viewport, the query, the slot ids and the rule.
 */
export function evaluateSlotFacts(
  viewport: string,
  query: string,
  facts: SlotPageFacts,
): SlotLayoutVerdict {
  const failures: SlotLayoutFailure[] = [];
  const push = (rule: string, slots: string[], detail: string): void => {
    failures.push({ viewport, query, slots, rule, detail });
  };

  // Every WINDOW_SLOTS id renders exactly one box, and no unknown slot renders.
  const counts = new Map<string, number>();
  for (const box of facts.boxes) counts.set(box.slot, (counts.get(box.slot) ?? 0) + 1);
  for (const slot of WINDOW_SLOTS) {
    const count = counts.get(slot) ?? 0;
    if (count === 0) {
      push("missing-slot", [slot], `expected one [data-window-slot="${slot}"], found none`);
    } else if (count > 1) {
      push(
        "duplicate-slot",
        [slot],
        `expected one [data-window-slot="${slot}"], found ${count}`,
      );
    }
  }
  for (const slot of counts.keys()) {
    if (!KNOWN_SLOTS.has(slot)) {
      push("unknown-slot", [slot], `[data-window-slot="${slot}"] is not in WINDOW_SLOTS`);
    }
  }

  const viewportTopPx = parseViewportTopPx(facts.viewportTopCss);
  const bannerSlotPx = parseViewportTopPx(facts.bannerSlotCss);
  const handDockClearPx = parseViewportTopPx(facts.handDockClearCss);
  const activityWPx = parseViewportTopPx(facts.activityWCss);
  const activityOpen = query.includes("activity=1");
  const topLimitPx =
    viewportTopPx !== null && bannerSlotPx !== null
      ? Math.max(viewportTopPx, bannerSlotPx)
      : null;
  const viewportRect: RectLike = {
    x: 0,
    y: 0,
    width: facts.viewport.width,
    height: facts.viewport.height,
  };

  // One box per id: duplicates already failed, so judge the first box of each id.
  const bySlot = new Map<string, RectLike>();
  for (const box of facts.boxes) {
    if (box.slot !== "" && !bySlot.has(box.slot)) bySlot.set(box.slot, box.rect);
  }

  for (const [slot, rect] of bySlot) {
    // (a) fully inside the viewport.
    if (!isRectInside(rect, viewportRect)) {
      push(
        "outside-viewport",
        [slot],
        `${slot} (${formatRect(rect)}) is outside the viewport (${formatRect(viewportRect)})`,
      );
    }
    // (b) top at or below max(--map-viewport-top, --banner-slot-h).
    if (topLimitPx === null) {
      push(
        "unresolved-top-clearance",
        [slot],
        `could not resolve --map-viewport-top (${facts.viewportTopCss ?? "null"}) or --banner-slot-h (${facts.bannerSlotCss ?? "null"})`,
      );
    } else if (rect.y < topLimitPx - GEOMETRY_EPS_PX) {
      push(
        "above-top-clearance",
        [slot],
        `${slot} top ${roundPx(rect.y)} is above max(--map-viewport-top=${roundPx(viewportTopPx ?? 0)}, --banner-slot-h=${roundPx(bannerSlotPx ?? 0)}) = ${roundPx(topLimitPx)}`,
      );
    }
    // (c) bottom at or above the hand-dock clearance.
    if (handDockClearPx === null) {
      push(
        "unresolved-hand-dock-clearance",
        [slot],
        `could not resolve --hand-dock-clear (${facts.handDockClearCss ?? "null"})`,
      );
    } else {
      const bottomLimit = facts.viewport.height - handDockClearPx;
      const bottom = rect.y + rect.height;
      if (bottom > bottomLimit + GEOMETRY_EPS_PX) {
        push(
          "covers-hand-dock",
          [slot],
          `${slot} bottom ${roundPx(bottom)} is below the hand-dock clearance ${roundPx(bottomLimit)} (viewport height ${roundPx(facts.viewport.height)} - --hand-dock-clear ${roundPx(handDockClearPx)})`,
        );
      }
    }
    // (e) with the Activity rail open, no slot's right edge goes under the rail.
    if (activityOpen) {
      if (activityWPx === null || !(activityWPx > 0)) {
        push(
          "unresolved-activity-clearance",
          [slot],
          `could not resolve a positive --activity-w (${facts.activityWCss ?? "null"})`,
        );
      } else {
        const rightLimit = facts.viewport.width - activityWPx;
        const right = rect.x + rect.width;
        if (right > rightLimit + GEOMETRY_EPS_PX) {
          push(
            "covers-activity-rail",
            [slot],
            `${slot} right ${roundPx(right)} exceeds the Activity rail clearance ${roundPx(rightLimit)} (viewport width ${roundPx(facts.viewport.width)} - --activity-w ${roundPx(activityWPx)})`,
          );
        }
      }
    }
  }

  // (d) no two boxes intersect unless the pair may coexist in one place.
  const entries = [...bySlot.entries()];
  for (let i = 0; i < entries.length; i += 1) {
    for (let j = i + 1; j < entries.length; j += 1) {
      const [slotA, rectA] = entries[i];
      const [slotB, rectB] = entries[j];
      if (!rectsIntersect(rectA, rectB)) continue;
      if (isAllowedIntersection(slotA, slotB)) continue;
      push(
        "overlap",
        [slotA, slotB],
        `${slotA} (${formatRect(rectA)}) intersects ${slotB} (${formatRect(rectB)})`,
      );
    }
  }

  // (f) the decision window keeps --slot-decision-min, except where the live geometry leaves
  // no room even from the left edge to the right column (the viewport edge clamp wins).
  let decisionMinEdgeClamped = false;
  const decisionRect = bySlot.get("decision");
  if (decisionRect) {
    const decisionMinPx = parseViewportTopPx(facts.decisionMinCss);
    const slotEdgePx = parseViewportTopPx(facts.slotEdgeCss);
    const centreEndPx = parseViewportTopPx(facts.centreEndCss);
    if (
      decisionMinPx === null ||
      slotEdgePx === null ||
      centreEndPx === null ||
      facts.decisionFrameWidth === null
    ) {
      push(
        "unresolved-decision-minimum",
        ["decision"],
        `could not resolve --slot-decision-min (${facts.decisionMinCss ?? "null"}), --slot-edge (${facts.slotEdgeCss ?? "null"}), --slot-centre-end (${facts.centreEndCss ?? "null"}) or the decision frame width (${String(facts.decisionFrameWidth)})`,
      );
    } else {
      const availableWidth = centreEndPx - slotEdgePx;
      decisionMinEdgeClamped = availableWidth < decisionMinPx - GEOMETRY_EPS_PX;
      if (decisionMinEdgeClamped) {
        if (facts.decisionFrameWidth < availableWidth - GEOMETRY_EPS_PX) {
          push(
            "decision-below-minimum",
            ["decision"],
            `decision frame width ${roundPx(facts.decisionFrameWidth)} is below the available width ${roundPx(availableWidth)} (--slot-centre-end ${roundPx(centreEndPx)} - --slot-edge ${roundPx(slotEdgePx)}) under the viewport edge clamp (--slot-decision-min ${roundPx(decisionMinPx)})`,
          );
        }
      } else if (facts.decisionFrameWidth < decisionMinPx - GEOMETRY_EPS_PX) {
        push(
          "decision-below-minimum",
          ["decision"],
          `decision frame width ${roundPx(facts.decisionFrameWidth)} is below --slot-decision-min ${roundPx(decisionMinPx)} (available width ${roundPx(availableWidth)} = --slot-centre-end ${roundPx(centreEndPx)} - --slot-edge ${roundPx(slotEdgePx)})`,
        );
      }
    }
  }

  return { failures, decisionMinEdgeClamped };
}

export type StackedCandidate = {
  coveringLabel: string;
  coveringRect: RectLike;
  /** The covering element is itself a decision dialog (not a banner / strategy table). */
  coveringIsDecisionDialog: boolean;
  /** This window's header rect, or `null` when it has no visible heading/title. */
  headerRect: RectLike | null;
  headerVisible: boolean;
};

export type StackedLowerWindow = {
  /** The lower window is a decision dialog (membership is decided by the caller). */
  isDecisionDialog: boolean;
  /**
   * The lower window is a full-screen overlay. A modal over a full-screen window (e.g. the
   * TransactionModal over the Council) is normal layering — only the Decisions panel is meant
   * to collapse to a pill — so a full-screen lower window is exempt (T-0443 review).
   */
  isFullscreenOverlay: boolean;
};

/**
 * `stacked`: both windows are decision dialogs (membership is decided by the caller) and the
 * lower one's header is still visible — it intersects the viewport and is not fully hidden
 * behind the covering window, i.e. part of it sticks out. A lower window whose header is
 * wholly behind the covering one (or absent) is not flagged here; `not-covered` keeps the
 * centre/primary-action information. A full-screen overlay as the lower window is exempt.
 */
export function evaluateStacked(
  candidates: StackedCandidate[],
  lower: StackedLowerWindow,
  viewport: RectLike,
): { ok: boolean; detail: string } {
  if (lower.isFullscreenOverlay) {
    return { ok: true, detail: "full-screen overlay below a modal is normal layering" };
  }
  if (!lower.isDecisionDialog) {
    return { ok: true, detail: "not a decision dialog below another decision dialog" };
  }
  const offenders = candidates.filter(
    (candidate) =>
      candidate.coveringIsDecisionDialog &&
      candidate.headerVisible &&
      candidate.headerRect !== null &&
      rectsIntersect(candidate.headerRect, viewport) &&
      !isRectInside(candidate.headerRect, candidate.coveringRect),
  );
  if (offenders.length === 0) {
    return {
      ok: true,
      detail:
        candidates.length === 0
          ? "no other decision window on top"
          : "no other decision window leaves this header visible",
    };
  }
  return {
    ok: false,
    detail: offenders
      .map((candidate) => `header still visible below "${candidate.coveringLabel}"`)
      .join("; "),
  };
}

export type ButtonClipFact = {
  label: string;
  buttonRect: RectLike;
  /**
   * The box left visible by the real clipping ancestors: viewport ∩ every ancestor (up to the
   * window) whose overflow clips. A window that does not clip does not shrink this box.
   */
  clipRect: RectLike;
  /**
   * Scrolling on the X axis would reveal the button — judged only for the ancestor that
   * actually clips the cut X edge (the binding clipper), not any scrollable ancestor.
   */
  revealableX: boolean;
  /** Same, for the Y axis / the ancestor clipping the cut Y edge. */
  revealableY: boolean;
};

/** Default per-axis tolerance (px) for `evaluateCentred` (T-0523). */
export const CENTRED_TOLERANCE_PX = 24;

export type CentredVerdict = { dx: number; dy: number; ok: boolean };

/**
 * `centred` (T-0523): how far the panel's centre sits from the free area's centre, per axis
 * (`dx` = panel centre − free centre, likewise `dy`). `ok` when both axes are within
 * `tolerancePx`, or the panel fills the free area on that axis (a full-bleed scene has no
 * centring to judge on the axis it spans — `evaluateCentred` still reports the raw offsets).
 * The free area is the caller's to define (viewport horizontally; from
 * `max(--map-viewport-top, --banner-slot-h)` to the bottom vertically).
 */
export function evaluateCentred(
  panel: RectLike,
  free: RectLike,
  tolerancePx = CENTRED_TOLERANCE_PX,
): CentredVerdict {
  const dx = panel.x + panel.width / 2 - (free.x + free.width / 2);
  const dy = panel.y + panel.height / 2 - (free.y + free.height / 2);
  const fillsX = panel.width >= free.width - GEOMETRY_EPS_PX;
  const fillsY = panel.height >= free.height - GEOMETRY_EPS_PX;
  const ok =
    (fillsX || Math.abs(dx) <= tolerancePx) && (fillsY || Math.abs(dy) <= tolerancePx);
  return { dx, dy, ok };
}

/**
 * `no-clipped-button`: an enabled button is clipped when it spills out of its clipping box on
 * an axis and the ancestor clipping that edge cannot scroll it into view on that axis. A
 * scrollable ancestor on the *other* axis, or one that does not clip the cut edge, does not
 * rescue the button (T-0443 review: the N6 "Score nothing" button cut by the panel's
 * `overflow:hidden` edge must fail even though an inner well scrolls).
 */
export function evaluateClippedButtons(buttons: ButtonClipFact[]): {
  ok: boolean;
  detail: string;
  clippedLabels: string[];
} {
  const clipped = buttons.filter((button) => {
    const cutX =
      button.buttonRect.x < button.clipRect.x - GEOMETRY_EPS_PX ||
      button.buttonRect.x + button.buttonRect.width >
        button.clipRect.x + button.clipRect.width + GEOMETRY_EPS_PX;
    const cutY =
      button.buttonRect.y < button.clipRect.y - GEOMETRY_EPS_PX ||
      button.buttonRect.y + button.buttonRect.height >
        button.clipRect.y + button.clipRect.height + GEOMETRY_EPS_PX;
    return (cutX && !button.revealableX) || (cutY && !button.revealableY);
  });
  const clippedLabels = clipped.map((button) => button.label);
  return {
    ok: clipped.length === 0,
    detail:
      clipped.length === 0
        ? `${buttons.length} enabled button(s) fully inside their window`
        : clipped.map((button) => `"${button.label.slice(0, 40)}" cut by its window`).join("; "),
    clippedLabels,
  };
}

/* ---------------------------------------------------------------- T-0668 findings ------------- */

/** Max vertical-centre or first-baseline difference (px) between siblings in a row (T-0668). */
export const ROW_ALIGN_TOLERANCE_PX = 2;

/** Max |left inset - right inset| (px) of a box's content box before it is flagged (T-0668). */
export const SIDE_INSET_TOLERANCE_PX = 4;

/** A row item taller than this (px) is a page/region/content block, not an inline row item. */
export const ROW_ITEM_MAX_HEIGHT_PX = 64;

/** Minimum height (px) of an equal-size full-height grid cell (VP track 64 px, dense cells 46 px). */
export const ROW_FULL_HEIGHT_CELL_MIN_PX = 40;

/** Minimum share of the map viewport width a full-width banner must cover (T-0668). */
export const BANNER_MIN_WIDTH_RATIO = 0.95;

/** One alignment/layout finding written to the audit sidecars (warning only, never a failure). */
export type LayoutFinding = {
  kind: "row-misalignment" | "side-inset" | "banner-width";
  label: string;
  detail: string;
};

export type RowItemFact = {
  label: string;
  /** Bounding box of the item's own text / icon content. */
  box: RectLike;
  /** First-line baseline y (box bottom for an icon-only item). */
  baseline: number;
  /** Hidden in the page (filtered again here so the verdict is self-contained). */
  hidden?: boolean;
  /** Page/region container (role=main/complementary/region/navigation/…) — not a row item. */
  region?: boolean;
  /** Block container holding other rows/blocks rather than a leaf text/icon/control. */
  container?: boolean;
  /** Empty box: no text and no icon/media. */
  empty?: boolean;
};

export type RowFact = {
  label: string;
  /** The row's computed `align-items` is `center`. */
  alignCenter: boolean;
  /** Direct children of one visual line of the flex/grid row. */
  items: RowItemFact[];
};

/**
 * `row-misalignment` (T-0668): inside a real single-line flex/grid row of inline content,
 * compare the leaf-ish children's text/icon boxes. With `align-items: center` their vertical
 * centres must agree within 2 px; otherwise their first-line baselines must. Skipped: hidden /
 * zero-size / empty items, containers taller than 64 px, page regions and blocks that hold
 * other rows (labels next to content columns are not a row of text), equal-size full-height
 * grid cells (VP track / dense tokens, whose boxes are cells not text), and children that do
 * not share a vertical line (stacked lists, grid rows). One finding per offending line, naming
 * the two extremes.
 */
export function evaluateRowAlignment(rows: RowFact[]): LayoutFinding[] {
  const findings: LayoutFinding[] = [];
  for (const row of rows) {
    const items = row.items.filter(
      (item) =>
        item.hidden !== true &&
        item.region !== true &&
        item.container !== true &&
        item.empty !== true &&
        item.box.width >= 1 &&
        item.box.height >= 1 &&
        item.box.height <= ROW_ITEM_MAX_HEIGHT_PX &&
        Number.isFinite(item.baseline),
    );
    if (items.length < 2) continue;
    /* Split into visual lines by vertical overlap: stacked list items / separate grid rows are
       never compared with one another. */
    const sorted = [...items].sort((a, b) => a.box.y - b.box.y || a.box.x - b.box.x);
    const lines: RowItemFact[][] = [];
    let lineBottom = -Infinity;
    for (const item of sorted) {
      const current = lines[lines.length - 1];
      if (current === undefined || item.box.y >= lineBottom - 0.5) {
        lines.push([item]);
        lineBottom = item.box.y + item.box.height;
      } else {
        current.push(item);
        lineBottom = Math.max(lineBottom, item.box.y + item.box.height);
      }
    }
    const metric = (item: RowItemFact): number =>
      row.alignCenter ? item.box.y + item.box.height / 2 : item.baseline;
    for (const line of lines) {
      if (line.length < 2) continue;
      /* A single-line grid of equal-size full-height cells (VP track squares 64 px, dense unit
         cells 46 px) has cell boxes, not text boxes: compare nothing there. */
      const firstBox = line[0].box;
      const equalFullHeightCells =
        firstBox.height >= ROW_FULL_HEIGHT_CELL_MIN_PX &&
        line.every(
          (item) =>
            Math.abs(item.box.height - firstBox.height) <= 0.5 &&
            Math.abs(item.box.width - firstBox.width) <= 0.5,
        );
      if (equalFullHeightCells) continue;
      let minItem = line[0];
      let maxItem = line[0];
      let minValue = metric(minItem);
      let maxValue = minValue;
      for (const item of line.slice(1)) {
        const value = metric(item);
        if (value < minValue) {
          minValue = value;
          minItem = item;
        }
        if (value > maxValue) {
          maxValue = value;
          maxItem = item;
        }
      }
      const delta = maxValue - minValue;
      if (delta > ROW_ALIGN_TOLERANCE_PX) {
        const what = row.alignCenter ? "vertical centres" : "first-line baselines";
        findings.push({
          kind: "row-misalignment",
          label: row.label,
          detail: `${row.label}: ${what} of "${minItem.label}" and "${maxItem.label}" differ by ${Math.round(delta * 10) / 10}px (max ${ROW_ALIGN_TOLERANCE_PX}px)`,
        });
      }
    }
  }
  return findings;
}

export type SideInsetFact = {
  label: string;
  /** Content-box inset from the border box's left edge (border + padding, px). */
  leftInset: number;
  /** Content-box inset from the border box's right edge (border + padding, px). */
  rightInset: number;
  /** A meaningful asymmetric element (close/dismiss button) explains the imbalance. */
  exempt?: boolean;
  /** The box is a flex/grid row (a leading/trailing disc/icon can sit on the low side). */
  isFlexOrGrid?: boolean;
  /** Any direct child is or contains an svg/img (one icon is enough to justify an inset). */
  hasIconChild?: boolean;
  /** Any direct child is absolutely positioned. */
  hasAbsoluteChild?: boolean;
  /** First element child is a disc/icon (leading marker). */
  firstChildIsDiscIcon?: boolean;
  /** Last element child is a disc/icon (trailing marker). */
  lastChildIsDiscIcon?: boolean;
};

/**
 * Whether a side-inset asymmetry has a meaningful explanation (T-0668): a close/dismiss
 * control, any direct child containing an icon (one is enough), an absolutely positioned
 * child, or a flex/grid row whose first/last element child is a disc/icon on the low-padding
 * side (e.g. the StrategyCard plate's leading disc beside `padding: 0 14px 0 4px`).
 */
export function isSideInsetExempt(fact: SideInsetFact): boolean {
  if (fact.exempt === true) return true;
  if (fact.hasIconChild === true || fact.hasAbsoluteChild === true) return true;
  if (fact.isFlexOrGrid === true) {
    if (fact.leftInset < fact.rightInset && fact.firstChildIsDiscIcon === true) return true;
    if (fact.rightInset < fact.leftInset && fact.lastChildIsDiscIcon === true) return true;
  }
  return false;
}

/**
 * `side-inset` (T-0668): for buttons, chips, notices and dialog headers, the content box
 * must sit equally far from both sides (border included) within 4 px, unless the box hosts a
 * meaningful asymmetric element (see `isSideInsetExempt`). Report only.
 */
export function evaluateSideInsets(facts: SideInsetFact[]): LayoutFinding[] {
  const findings: LayoutFinding[] = [];
  for (const fact of facts) {
    if (isSideInsetExempt(fact)) continue;
    const delta = Math.abs(fact.leftInset - fact.rightInset);
    if (delta > SIDE_INSET_TOLERANCE_PX) {
      findings.push({
        kind: "side-inset",
        label: fact.label,
        detail: `${fact.label}: left inset ${Math.round(fact.leftInset * 10) / 10}px vs right inset ${Math.round(fact.rightInset * 10) / 10}px (Δ ${Math.round(delta * 10) / 10}px, max ${SIDE_INSET_TOLERANCE_PX}px)`,
      });
    }
  }
  return findings;
}

export type BandFact = {
  label: string;
  /** The band's rendered width in px. */
  width: number;
};

/**
 * `banner-width` (T-0668): an element meant to span the screen (`data-audit-band`, or a
 * role=status/alert band inside a full-viewport fixed layer) must cover at least 95 % of the
 * map viewport width. A part-width banner leaves a gap beside it, like the phase announcement
 * report. Report only.
 */
export function evaluateBannerWidths(bands: BandFact[], viewportWidth: number): LayoutFinding[] {
  const findings: LayoutFinding[] = [];
  if (!(viewportWidth > 0)) return findings;
  const minWidth = viewportWidth * BANNER_MIN_WIDTH_RATIO;
  for (const band of bands) {
    if (band.width < minWidth - GEOMETRY_EPS_PX) {
      const percent = Math.round((band.width / viewportWidth) * 100);
      findings.push({
        kind: "banner-width",
        label: band.label,
        detail: `${band.label}: covers ${Math.round(band.width)}px of the ${Math.round(viewportWidth)}px viewport (${percent}%, needs >= ${Math.round(BANNER_MIN_WIDTH_RATIO * 100)}%)`,
      });
    }
  }
  return findings;
}
