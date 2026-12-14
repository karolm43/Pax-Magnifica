import { describe, expect, it } from "vitest";
import {
  evaluateBannerTopSlot,
  evaluateCentred,
  evaluateClippedButtons,
  evaluateStacked,
  isRectInside,
  parseViewportTopPx,
  reactionBannerMarker,
  rectsIntersect,
  type BannerTopSlotInput,
  type ButtonClipFact,
  type RectLike,
  type StackedCandidate,
  type StackedLowerWindow,
} from "./windowChecks";

const VIEWPORT: RectLike = { x: 0, y: 0, width: 1920, height: 1080 };
const VIEWPORT_TOP = 114; // --app-header-height 60px + --map-tabs-height 54px

describe("isRectInside / rectsIntersect", () => {
  it("accepts a rect fully inside, and rejects one spilling out", () => {
    const outer: RectLike = { x: 100, y: 100, width: 400, height: 300 };
    expect(isRectInside({ x: 120, y: 120, width: 50, height: 20 }, outer)).toBe(true);
    expect(isRectInside({ x: 480, y: 120, width: 50, height: 20 }, outer)).toBe(false);
    expect(isRectInside({ x: 100, y: 100, width: 400, height: 300 }, outer)).toBe(true);
    // Sub-eps spill is layout rounding, not clipping.
    expect(isRectInside({ x: 100, y: 100, width: 401, height: 300 }, outer)).toBe(true);
  });

  it("needs a real overlap, not a touching edge", () => {
    const a: RectLike = { x: 0, y: 0, width: 100, height: 100 };
    expect(rectsIntersect(a, { x: 50, y: 50, width: 100, height: 100 })).toBe(true);
    expect(rectsIntersect(a, { x: 100, y: 0, width: 100, height: 100 })).toBe(false);
    expect(rectsIntersect(a, { x: 300, y: 300, width: 10, height: 10 })).toBe(false);
  });
});

describe("parseViewportTopPx", () => {
  it("parses a resolved px value", () => {
    expect(parseViewportTopPx("114px")).toBe(114);
    expect(parseViewportTopPx(" 60px ")).toBe(60);
  });

  it("returns null for anything unresolved (never a silent 0)", () => {
    // An undefined custom property makes the computed `top` come back as `auto`.
    expect(parseViewportTopPx("auto")).toBeNull();
    expect(parseViewportTopPx("")).toBeNull();
    expect(parseViewportTopPx(null)).toBeNull();
    expect(parseViewportTopPx(undefined)).toBeNull();
    expect(parseViewportTopPx("calc(60px + 54px)")).toBeNull();
  });
});

describe("evaluateBannerTopSlot", () => {
  const banner = (overrides: Omit<BannerTopSlotInput, "inRow">) =>
    evaluateBannerTopSlot({ inRow: false, ...overrides });

  it("passes in the fixed top slot (viewport top + 8px) when uncovered", () => {
    const verdict = banner({
      top: VIEWPORT_TOP + 8,
      viewportTopPx: VIEWPORT_TOP,
      coveringHits: [],
    });
    expect(verdict.ok).toBe(true);
  });

  it("passes at the tolerance edge and above the slot (full-screen title row)", () => {
    expect(
      banner({ top: VIEWPORT_TOP + 40, viewportTopPx: VIEWPORT_TOP, coveringHits: [] }).ok,
    ).toBe(true);
    expect(banner({ top: 10, viewportTopPx: VIEWPORT_TOP, coveringHits: [] }).ok).toBe(true);
  });

  it("fails a banner floating mid-map (the held-play finding)", () => {
    const verdict = banner({ top: 540, viewportTopPx: VIEWPORT_TOP, coveringHits: [] });
    expect(verdict.ok).toBe(false);
    expect(verdict.detail).toContain("below the top slot");
  });

  it("fails a banner in the slot but covered at its centre or a button", () => {
    const verdict = banner({
      top: VIEWPORT_TOP + 8,
      viewportTopPx: VIEWPORT_TOP,
      coveringHits: ['primary action: "Strategy secondary"'],
    });
    expect(verdict.ok).toBe(false);
    expect(verdict.detail).toContain("covered");
  });

  it("fails (does not silently pass) when --map-viewport-top cannot be resolved", () => {
    const verdict = banner({ top: VIEWPORT_TOP + 8, viewportTopPx: null, coveringHits: [] });
    expect(verdict.ok).toBe(false);
    expect(verdict.detail).toContain("could not resolve");
  });

  it("exempts the position of an in-row banner (Council status row) but not coverage", () => {
    // The in-row banner sits near the bottom of the Council window, far below the slot.
    const placed = evaluateBannerTopSlot({
      top: 685,
      viewportTopPx: VIEWPORT_TOP,
      inRow: true,
      coveringHits: [],
    });
    expect(placed.ok).toBe(true);
    expect(placed.detail).toContain("in-row");

    const covered = evaluateBannerTopSlot({
      top: 685,
      viewportTopPx: VIEWPORT_TOP,
      inRow: true,
      coveringHits: ['centre: div "TransactionModal"'],
    });
    expect(covered.ok).toBe(false);
    expect(covered.detail).toContain("covered");

    // Position exempt also means an unresolved viewport top does not fail it.
    const unresolved = evaluateBannerTopSlot({
      top: 685,
      viewportTopPx: null,
      inRow: true,
      coveringHits: [],
    });
    expect(unresolved.ok).toBe(true);
  });
});

describe("reactionBannerMarker", () => {
  const matches = (html: string, label: string): boolean => {
    document.body.innerHTML = html;
    return document.querySelector(reactionBannerMarker(label)) !== null;
  };

  it("matches a lone frame named after the window (single-banner case)", () => {
    const frame = `<aside data-reaction-banner aria-label="Sabotage window"></aside>`;
    expect(matches(frame, "Sabotage window")).toBe(true);
    expect(matches(frame, "Reaction window")).toBe(false);
  });

  it("matches each row when both windows share one frame named after both", () => {
    // BottomHandDock names the merged frame "Sabotage and reaction windows" (T-0434); the old
    // frame-label selector missed it on combined keys (07.4, 08.3, 09.3, 26.1).
    const html = `
      <aside data-reaction-banner data-stack aria-label="Sabotage and reaction windows">
        <div data-reaction-row aria-label="Sabotage window"></div>
        <div data-reaction-row aria-label="Reaction window"></div>
      </aside>`;
    expect(matches(html, "Sabotage window")).toBe(true);
    expect(matches(html, "Reaction window")).toBe(true);
  });

  it("does not match a row without the banner frame, nor the wrong label", () => {
    expect(matches(`<div data-reaction-row aria-label="Sabotage window"></div>`, "Sabotage window")).toBe(
      false,
    );
    const pauseOnly = `<aside data-reaction-banner aria-label="Reaction window"></aside>`;
    expect(matches(pauseOnly, "Sabotage window")).toBe(false);
    expect(matches(pauseOnly, "Reaction window")).toBe(true);
  });

  it("matches nothing when no banner is mounted", () => {
    expect(matches("", "Sabotage window")).toBe(false);
    expect(matches("", "Reaction window")).toBe(false);
  });
});

describe("evaluateStacked", () => {
  const coveringRect: RectLike = { x: 400, y: 200, width: 560, height: 400 };
  const candidate = (overrides: Partial<StackedCandidate>): StackedCandidate => ({
    coveringLabel: "Fleet pool",
    coveringRect,
    coveringIsDecisionDialog: true,
    headerRect: { x: 380, y: 160, width: 360, height: 32 }, // sticks out above the covering window
    headerVisible: true,
    ...overrides,
  });
  const lower = (overrides: Partial<StackedLowerWindow>): StackedLowerWindow => ({
    isDecisionDialog: true,
    isFullscreenOverlay: false,
    ...overrides,
  });

  it("fails when both are decision dialogs and the lower header sticks out", () => {
    const verdict = evaluateStacked([candidate({})], lower({}), VIEWPORT);
    expect(verdict.ok).toBe(false);
    expect(verdict.detail).toContain("Fleet pool");
  });

  it("passes when the lower header is wholly behind the covering window", () => {
    const verdict = evaluateStacked(
      [candidate({ headerRect: { x: 420, y: 220, width: 300, height: 32 } })],
      lower({}),
      VIEWPORT,
    );
    expect(verdict.ok).toBe(true);
  });

  it("passes when there is no visible header to leave showing", () => {
    expect(evaluateStacked([candidate({ headerVisible: false })], lower({}), VIEWPORT).ok).toBe(true);
    expect(
      evaluateStacked(
        [candidate({ headerRect: null, headerVisible: false })],
        lower({}),
        VIEWPORT,
      ).ok,
    ).toBe(true);
  });

  it("passes when the covering element is not a decision dialog (e.g. the banner slot)", () => {
    const verdict = evaluateStacked(
      [candidate({ coveringIsDecisionDialog: false })],
      lower({}),
      VIEWPORT,
    );
    expect(verdict.ok).toBe(true);
  });

  it("passes when the lower window is not a decision dialog (e.g. the strategy table)", () => {
    const verdict = evaluateStacked([candidate({})], lower({ isDecisionDialog: false }), VIEWPORT);
    expect(verdict.ok).toBe(true);
  });

  it("exempts a full-screen overlay below a modal (normal layering, e.g. over the Council)", () => {
    const verdict = evaluateStacked(
      [candidate({ coveringLabel: "Transaction" })],
      lower({ isFullscreenOverlay: true }),
      VIEWPORT,
    );
    expect(verdict.ok).toBe(true);
    expect(verdict.detail).toContain("full-screen");
  });

  it("still fails a normal dialog below a full-screen overlay that covers it", () => {
    const verdict = evaluateStacked(
      [candidate({ coveringLabel: "Galactic Council" })],
      lower({}),
      VIEWPORT,
    );
    expect(verdict.ok).toBe(false);
  });

  it("passes with no covering decision window at all", () => {
    expect(evaluateStacked([], lower({}), VIEWPORT).ok).toBe(true);
  });
});

describe("evaluateCentred", () => {
  // Free area below the top bar at 1920x1080: top = --map-viewport-top 114px.
  const free: RectLike = { x: 0, y: 114, width: 1920, height: 966 };
  const centredPanel: RectLike = { x: 710, y: 397, width: 500, height: 400 };

  it("passes a panel centred in the free area (dx/dy 0)", () => {
    const verdict = evaluateCentred(centredPanel, free);
    expect(verdict).toEqual({ dx: 0, dy: 0, ok: true });
  });

  it("passes within the 24px tolerance and reports the signed offset", () => {
    const verdict = evaluateCentred({ ...centredPanel, x: 710 + 20, y: 397 - 24 }, free);
    expect(verdict.dx).toBe(20);
    expect(verdict.dy).toBe(-24);
    expect(verdict.ok).toBe(true);
  });

  it("fails a panel off-centre horizontally, with the signed dx", () => {
    const verdict = evaluateCentred({ ...centredPanel, x: 710 + 120 }, free);
    expect(verdict.dx).toBe(120);
    expect(verdict.dy).toBe(0);
    expect(verdict.ok).toBe(false);
  });

  it("fails a panel off-centre vertically (the exploration finding: centred in the viewport, not the free area)", () => {
    // Centred in the full 1920x1080 viewport: centre y 540 vs free-area centre 597.
    const panel: RectLike = { x: 520, y: 340, width: 880, height: 400 };
    const verdict = evaluateCentred(panel, free);
    expect(verdict.dx).toBe(0);
    expect(verdict.dy).toBe(-57);
    expect(verdict.ok).toBe(false);
  });

  it("passes an axis the panel fills, even when the raw offset is large", () => {
    // Full-bleed width and a panel as tall as the free area: nothing to centre on either axis.
    const verdict = evaluateCentred({ x: 0, y: 114, width: 1920, height: 966 }, free);
    expect(verdict).toEqual({ dx: 0, dy: 0, ok: true });
    // Wider/taller than the free area and shifted: fills both axes, so ok despite dx/dy.
    const overflow = evaluateCentred({ x: -40, y: 0, width: 2000, height: 1080 }, free);
    expect(overflow.ok).toBe(true);
    expect(overflow.dx).toBe(0);
    expect(overflow.dy).toBe(-57);
  });

  it("judges the axes independently: fills X but off-centre in Y still fails", () => {
    const verdict = evaluateCentred({ x: 0, y: 200, width: 1920, height: 400 }, free);
    expect(verdict.dx).toBe(0);
    expect(verdict.ok).toBe(false);
  });

  it("honours a custom tolerance", () => {
    const panel = { ...centredPanel, x: centredPanel.x + 30 };
    expect(evaluateCentred(panel, free).ok).toBe(false);
    expect(evaluateCentred(panel, free, 48).ok).toBe(true);
  });
});

describe("evaluateClippedButtons", () => {
  const windowBox: RectLike = { x: 100, y: 100, width: 460, height: 300 };
  const button = (overrides: Partial<ButtonClipFact>): ButtonClipFact => ({
    label: "Score nothing",
    buttonRect: { x: 120, y: 360, width: 160, height: 32 }, // inside the clip box
    clipRect: windowBox,
    revealableX: false,
    revealableY: false,
    ...overrides,
  });
  const cutAtBottom: RectLike = { x: 120, y: 390, width: 160, height: 32 }; // 390..422 vs box bottom 400

  it("passes when every enabled button is fully inside its clip box", () => {
    const verdict = evaluateClippedButtons([button({})]);
    expect(verdict.ok).toBe(true);
    expect(verdict.clippedLabels).toEqual([]);
  });

  it("fails a button cut by the window's bottom edge (the status-window finding)", () => {
    const verdict = evaluateClippedButtons([button({ buttonRect: cutAtBottom })]);
    expect(verdict.ok).toBe(false);
    expect(verdict.clippedLabels).toEqual(["Score nothing"]);
  });

  it("passes a bottom-cut button the Y-binding clipper can scroll to", () => {
    const verdict = evaluateClippedButtons([
      button({ buttonRect: cutAtBottom, revealableY: true }),
    ]);
    expect(verdict.ok).toBe(true);
  });

  it("fails a bottom-cut button when only the X axis can reveal it (N6 shape)", () => {
    // The panel's overflow:hidden clips the bottom edge; an inner well scrolling on X (or any
    // other axis/ancestor) must not rescue it.
    const verdict = evaluateClippedButtons([
      button({ buttonRect: cutAtBottom, revealableX: true, revealableY: false }),
    ]);
    expect(verdict.ok).toBe(false);
  });

  it("fails a side-cut button when only the Y axis can reveal it", () => {
    const verdict = evaluateClippedButtons([
      button({
        buttonRect: { x: 500, y: 120, width: 160, height: 32 }, // right edge 660 vs box right 560
        revealableY: true,
        revealableX: false,
      }),
    ]);
    expect(verdict.ok).toBe(false);
  });

  it("passes a side-cut button the X-binding clipper can scroll to", () => {
    const verdict = evaluateClippedButtons([
      button({
        buttonRect: { x: 500, y: 120, width: 160, height: 32 },
        revealableX: true,
      }),
    ]);
    expect(verdict.ok).toBe(true);
  });

  it("fails a button cut on both axes when only one axis can reveal it", () => {
    const verdict = evaluateClippedButtons([
      button({
        buttonRect: { x: 500, y: 390, width: 160, height: 32 },
        revealableY: true,
        revealableX: false,
      }),
    ]);
    expect(verdict.ok).toBe(false);
  });

  it("passes an empty window (some windows legitimately have no buttons here)", () => {
    expect(evaluateClippedButtons([]).ok).toBe(true);
  });
});
