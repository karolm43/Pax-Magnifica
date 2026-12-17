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
