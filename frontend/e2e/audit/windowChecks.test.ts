import { describe, expect, it } from "vitest";
import { WINDOW_SLOTS, type WindowSlotId } from "../../src/shared/layout/windowSlots";
import {
  EXPECTED_DECISION_MIN_EDGE_CLAMP,
  evaluateBannerTopSlot,
  evaluateBannerWidths,
  evaluateCentred,
  evaluateClippedButtons,
  evaluateDecisionEdgeClampDrift,
  evaluateRowAlignment,
  evaluateSideInsets,
  evaluateSlotFacts,
  evaluateStacked,
  isRectInside,
  parseViewportTopPx,
  reactionBannerMarker,
  rectsIntersect,
  type BannerTopSlotInput,
  type BandFact,
  type ButtonClipFact,
  type RectLike,
  type RowFact,
  type RowItemFact,
  type SideInsetFact,
  type SlotBoxFact,
  type SlotPageFacts,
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

describe("evaluateRowAlignment (T-0668)", () => {
  const item = (
    label: string,
    box: RectLike,
    baseline: number,
    extra: Partial<RowItemFact> = {},
  ): RowItemFact => ({ label, box, baseline, ...extra });
  const row = (overrides: Partial<RowFact>): RowFact => ({
    label: "div.row",
    alignCenter: true,
    items: [
      item("Icon", { x: 10, y: 10, width: 16, height: 16 }, 23),
      item("Label", { x: 34, y: 10, width: 80, height: 16 }, 23),
    ],
    ...overrides,
  });

  it("passes an align-items:center row whose children share a vertical centre line", () => {
    const findings = evaluateRowAlignment([row({ alignCenter: true })]);
    expect(findings).toEqual([]);
  });

  it("fails an align-items:center row whose children's centres differ by more than 2px", () => {
    const findings = evaluateRowAlignment([
      row({
        alignCenter: true,
        items: [
          item("Icon", { x: 10, y: 10, width: 16, height: 16 }, 23),
          item("Label", { x: 34, y: 15, width: 80, height: 16 }, 28), // centre 23 vs 18 (5px lower)
        ],
      }),
    ]);
    expect(findings).toHaveLength(1);
    expect(findings[0]?.kind).toBe("row-misalignment");
    expect(findings[0]?.detail).toContain("vertical centres");
  });

  it("fails a baseline row whose first-line baselines differ by more than 2px", () => {
    const findings = evaluateRowAlignment([
      row({
        alignCenter: false,
        items: [
          item("Title", { x: 10, y: 10, width: 80, height: 20 }, 26),
          item("Meta", { x: 100, y: 10, width: 40, height: 20 }, 31),
        ],
      }),
    ]);
    expect(findings).toHaveLength(1);
    expect(findings[0]?.kind).toBe("row-misalignment");
    expect(findings[0]?.detail).toContain("baselines");
  });

  it("passes within the 2px tolerance and ignores a single child, hidden and zero-size items", () => {
    const within = evaluateRowAlignment([
      row({
        items: [
          item("Icon", { x: 10, y: 10, width: 16, height: 16 }, 23),
          item("Label", { x: 34, y: 12, width: 80, height: 16 }, 25),
        ],
      }),
    ]);
    expect(within).toEqual([]);

    const single = evaluateRowAlignment([
      row({ alignCenter: false, items: [item("Alone", { x: 10, y: 10, width: 80, height: 16 }, 22)] }),
    ]);
    expect(single).toEqual([]);

    const ignored = evaluateRowAlignment([
      row({
        alignCenter: true,
        items: [
          item("Visible", { x: 10, y: 10, width: 16, height: 16 }, 18),
          { ...item("Hidden", { x: 34, y: 40, width: 80, height: 16 }, 48), hidden: true },
          item("Zero", { x: 34, y: 50, width: 0, height: 0 }, 50),
        ],
      }),
    ]);
    expect(ignored).toEqual([]);
  });

  it("uses the centre line (not the baseline) when align-items is center", () => {
    // Same centres, baselines differ by 6px: a centred row must pass.
    expect(
      evaluateRowAlignment([
        row({
          alignCenter: true,
          items: [
            item("Icon", { x: 10, y: 10, width: 16, height: 16 }, 16),
            item("Label", { x: 34, y: 10, width: 80, height: 16 }, 22),
          ],
        }),
      ]),
    ).toEqual([]);
    // Same baselines, centres differ by 6px: a centred row must fail.
    expect(
      evaluateRowAlignment([
        row({
          alignCenter: true,
          items: [
            item("Icon", { x: 10, y: 10, width: 16, height: 16 }, 22),
            item("Label", { x: 34, y: 16, width: 80, height: 24 }, 22),
          ],
        }),
      ]),
    ).toHaveLength(1);
  });

  /* False-positive shapes from the T-0668 sample shot: none of them is a real single-line row
     of inline content, so none may warn. */

  it("ignores page/region containers (the map sidebar vs the strategy card)", () => {
    expect(
      evaluateRowAlignment([
        row({
          label: "div._mapContainer",
          alignCenter: false,
          items: [
            item("div._sidebar", { x: 0, y: 60, width: 300, height: 900 }, 700),
            item("div.YourStrategyCard", { x: 1660, y: 60, width: 260, height: 900 }, 700),
          ],
        }),
      ]),
    ).toEqual([]);
    // Marked as a region even when short.
    expect(
      evaluateRowAlignment([
        row({
          alignCenter: true,
          items: [
            item("main", { x: 0, y: 10, width: 80, height: 20 }, 20, { region: true }),
            item("Label", { x: 90, y: 20, width: 80, height: 20 }, 30),
          ],
        }),
      ]),
    ).toEqual([]);
  });

  it("ignores a label next to a content block (section label vs sides block)", () => {
    expect(
      evaluateRowAlignment([
        row({
          label: "div._section 'Turn order (initiative)'",
          alignCenter: false,
          items: [
            item("span._label", { x: 10, y: 10, width: 120, height: 18 }, 24),
            item("div.sides", { x: 140, y: 10, width: 200, height: 48 }, 46, {
              container: true,
            }),
          ],
        }),
      ]),
    ).toEqual([]);
  });

  it("ignores a title next to an actions block (Battle! title vs actions)", () => {
    expect(
      evaluateRowAlignment([
        row({
          label: "div._body 'Battle!'",
          alignCenter: false,
          items: [
            item("b._title", { x: 10, y: 10, width: 80, height: 24 }, 30),
            item("div._actions", { x: 100, y: 10, width: 260, height: 44 }, 52, {
              container: true,
            }),
          ],
        }),
      ]),
    ).toEqual([]);
  });

  it("ignores a spanning grid icon next to a row-2 item (per-line split, Ordinian/Revelation header)", () => {
    // The collector puts a row-spanning grid icon and the row-2 small text on separate lines,
    // so each emitted RowFact has a single item and neither can warn.
    const rows: RowFact[] = [
      row({
        label: 'span "Invasion301 · Ordinian/Revelation (Basti"',
        alignCenter: true,
        items: [item("svg", { x: 10, y: 10, width: 18, height: 36 }, 28)],
      }),
      row({
        label: 'span "Invasion301 · Ordinian/Revelation (Basti"',
        alignCenter: true,
        items: [
          item(
            'small "301 · Ordinian/Revelation - Bastion"',
            { x: 34, y: 38, width: 140, height: 13 },
            46,
          ),
        ],
      }),
    ];
    expect(evaluateRowAlignment(rows)).toEqual([]);
  });

  it("ignores stacked / wrapped list lines (collector emits one RowFact per visual line)", () => {
    // A column list emits nothing; a wrapped list's lines are emitted separately, each single.
    expect(evaluateRowAlignment([])).toEqual([]);
    expect(
      evaluateRowAlignment([
        row({
          label: "ul._lines",
          alignCenter: false,
          items: [item("li:first", { x: 10, y: 10, width: 120, height: 16 }, 22)],
        }),
        row({
          label: "ul._lines",
          alignCenter: false,
          items: [item("li:second", { x: 10, y: 34, width: 120, height: 16 }, 46)],
        }),
      ]),
    ).toEqual([]);
  });

  it("ignores equal-size full-height grid cells (VP track squares, dense cells) and empty boxes", () => {
    // VP track: 64px cells, first-line baselines differ by 7.8px between cells.
    expect(
      evaluateRowAlignment([
        row({
          label: 'div._track "12345678910"',
          alignCenter: false,
          items: [
            item('div._square "1"', { x: 0, y: 0, width: 124, height: 64 }, 62.8),
            item('div._square "2"', { x: 124, y: 0, width: 124, height: 64 }, 55),
          ],
        }),
      ]),
    ).toEqual([]);
    // Dense unit cells: 52x46, 3px baseline difference.
    expect(
      evaluateRowAlignment([
        row({
          label: 'div._denseGrid "46368"',
          alignCenter: false,
          items: [
            item('div._denseCell "4"', { x: 0, y: 0, width: 52, height: 46 }, 30),
            item('div._denseCell "0"', { x: 55, y: 0, width: 52, height: 46 }, 27),
          ],
        }),
      ]),
    ).toEqual([]);
    // Small equal boxes (< 40px) are not full-height cells: they still warn.
    expect(
      evaluateRowAlignment([
        row({
          alignCenter: false,
          items: [
            item("span", { x: 0, y: 0, width: 40, height: 16 }, 22),
            item("span", { x: 50, y: 0, width: 40, height: 16 }, 26),
          ],
        }),
      ]),
    ).toHaveLength(1);
    // Empty cell boxes are skipped individually.
    expect(
      evaluateRowAlignment([
        row({
          label: "div._track",
          alignCenter: true,
          items: [
            item("div.square", { x: 10, y: 10, width: 16, height: 16 }, 18, { empty: true }),
            item("div.square", { x: 30, y: 14, width: 16, height: 16 }, 22),
          ],
        }),
      ]),
    ).toEqual([]);
  });

  /* True positives from the sample shot: an icon next to a short label in one centred row. */

  it("warns on the trade-goods text/icon pair (centres differ by 3.2px)", () => {
    const findings = evaluateRowAlignment([
      row({
        label: "div._tradeGoodsContainer '0'",
        alignCenter: true,
        items: [
          item("p._text '0'", { x: 10, y: 10, width: 18, height: 16 }, 23),
          item("img._tradeGoodsImage", { x: 34, y: 13.2, width: 18, height: 16 }, 26.2),
        ],
      }),
    ]);
    expect(findings).toHaveLength(1);
    expect(findings[0]?.kind).toBe("row-misalignment");
    expect(findings[0]?.detail).toContain("vertical centres");
    expect(findings[0]?.detail).toContain("3.2px");
  });

  it("warns on the commodities text/icon pair (centres differ by 2.4px)", () => {
    const findings = evaluateRowAlignment([
      row({
        label: "div._commoditiesContainer '0/2'",
        alignCenter: true,
        items: [
          item("p._text '0/2'", { x: 10, y: 10, width: 26, height: 16 }, 23),
          item("img._commoditiesImage", { x: 42, y: 12.4, width: 18, height: 16 }, 25.4),
        ],
      }),
    ]);
    expect(findings).toHaveLength(1);
    expect(findings[0]?.detail).toContain("vertical centres");
    expect(findings[0]?.detail).toContain("2.4px");
  });
});

describe("evaluateSideInsets (T-0668)", () => {
  const fact = (overrides: Partial<SideInsetFact>): SideInsetFact => ({
    label: "button.Primary",
    leftInset: 12,
    rightInset: 12,
    exempt: false,
    ...overrides,
  });

  it("passes an evenly inset box and one within the 4px tolerance", () => {
    expect(evaluateSideInsets([fact({})])).toEqual([]);
    expect(evaluateSideInsets([fact({ leftInset: 12, rightInset: 15.5 })])).toEqual([]);
  });

  it("fails a box whose content sits closer to one side by more than 4px", () => {
    const findings = evaluateSideInsets([fact({ leftInset: 24, rightInset: 19 })]);
    expect(findings).toHaveLength(1);
    expect(findings[0]?.kind).toBe("side-inset");
    expect(findings[0]?.detail).toContain("left inset 24px vs right inset 19px");
  });

  it("exempts a box with a close/dismiss control", () => {
    const closeButton = evaluateSideInsets([fact({ leftInset: 24, rightInset: 12, exempt: true })]);
    expect(closeButton).toEqual([]);
  });

  it("exempts any direct child containing one icon, or an absolutely positioned child", () => {
    expect(
      evaluateSideInsets([fact({ leftInset: 24, rightInset: 12, hasIconChild: true })]),
    ).toEqual([]);
    expect(
      evaluateSideInsets([fact({ leftInset: 24, rightInset: 12, hasAbsoluteChild: true })]),
    ).toEqual([]);
    // Without either fact the same box is an offender.
    expect(evaluateSideInsets([fact({ leftInset: 24, rightInset: 12 })])).toHaveLength(1);
  });

  it("exempts a flex/grid row whose first/last child is a disc/icon on the low-padding side", () => {
    // StrategyCard _plate: padding 0 14px 0 4px - leading disc sits on the 4px (left) side.
    expect(
      evaluateSideInsets([
        fact({
          label: "div._plate",
          leftInset: 4,
          rightInset: 14,
          isFlexOrGrid: true,
          firstChildIsDiscIcon: true,
        }),
      ]),
    ).toEqual([]);
    // A trailing disc on the right (low) side is exempt too.
    expect(
      evaluateSideInsets([
        fact({
          leftInset: 14,
          rightInset: 4,
          isFlexOrGrid: true,
          lastChildIsDiscIcon: true,
        }),
      ]),
    ).toEqual([]);
    // A disc on the high-padding side does not explain the imbalance.
    expect(
      evaluateSideInsets([
        fact({
          leftInset: 14,
          rightInset: 4,
          isFlexOrGrid: true,
          firstChildIsDiscIcon: true,
        }),
      ]),
    ).toHaveLength(1);
    // The row exemption only applies to flex/grid boxes.
    expect(
      evaluateSideInsets([
        fact({
          leftInset: 4,
          rightInset: 14,
          isFlexOrGrid: false,
          firstChildIsDiscIcon: true,
        }),
      ]),
    ).toHaveLength(1);
  });

  it("reports every non-exempt offender", () => {
    const findings = evaluateSideInsets([
      fact({ label: "one", leftInset: 0, rightInset: 10 }),
      fact({ label: "two", leftInset: 4, rightInset: 4 }),
      fact({ label: "three", leftInset: 20, rightInset: 10, exempt: true }),
      fact({ label: "four", leftInset: 10, rightInset: 20 }),
    ]);
    expect(findings.map((finding) => finding.label)).toEqual(["one", "four"]);
  });
});

describe("evaluateBannerWidths (T-0668)", () => {
  const band = (width: number): BandFact => ({ label: "div.band", width });
  const VIEWPORT_WIDTH = 1920;

  it("passes a full-width band and one exactly at the 95% edge", () => {
    expect(evaluateBannerWidths([band(1920)], VIEWPORT_WIDTH)).toEqual([]);
    expect(evaluateBannerWidths([band(VIEWPORT_WIDTH * 0.95)], VIEWPORT_WIDTH)).toEqual([]);
  });

  it("fails a part-width banner that covers less than 95% of the map viewport", () => {
    const findings = evaluateBannerWidths([band(960)], VIEWPORT_WIDTH);
    expect(findings).toHaveLength(1);
    expect(findings[0]?.kind).toBe("banner-width");
    expect(findings[0]?.detail).toContain("960px of the 1920px viewport (50%");
  });

  it("judges each band against the viewport width (other sweep sizes too)", () => {
    expect(evaluateBannerWidths([band(1366)], 1366)).toEqual([]);
    expect(evaluateBannerWidths([band(1250)], 1366)).toHaveLength(1);
    expect(evaluateBannerWidths([band(800)], 1366)).toHaveLength(1);
  });
});

describe("evaluateSlotFacts (T-0741)", () => {
  /** Non-overlapping 100x100 boxes for every WINDOW_SLOTS id inside the 1920x1080 viewport. */
  function slotBoxes(overrides: Partial<Record<WindowSlotId, RectLike>> = {}): SlotBoxFact[] {
    return WINDOW_SLOTS.map((slot, index) => ({
      slot,
      rect:
        overrides[slot] ?? {
          x: 10 + (index % 4) * 120,
          y: 120 + Math.floor(index / 4) * 120,
          width: 100,
          height: 100,
        },
    }));
  }

  function facts(overrides: Partial<SlotPageFacts> = {}): SlotPageFacts {
    return {
      viewport: { width: 1920, height: 1080 },
      viewportTopCss: "114px",
      bannerSlotCss: "0px",
      handDockClearCss: "54px",
      activityWCss: "0px",
      decisionMinCss: "720px",
      slotEdgeCss: "16px",
      centreEndCss: "1428px",
      decisionFrameWidth: 720,
      boxes: slotBoxes(),
      ...overrides,
    };
  }

  const verdict = (query: string, input: SlotPageFacts) =>
    evaluateSlotFacts("1920x1080", query, input);

  const rules = (query: string, input: SlotPageFacts): string[] =>
    verdict(query, input).failures.map((failure) => failure.rule);

  it("passes the base layout with no failures and no edge clamp", () => {
    expect(verdict("/dev/slots", facts())).toEqual({
      failures: [],
      decisionMinEdgeClamped: false,
    });
  });

  it("fails a slot box outside the viewport", () => {
    const out = verdict(
      "/dev/slots",
      facts({ boxes: slotBoxes({ chat: { x: 1900, y: 120, width: 100, height: 100 } }) }),
    );
    expect(out.failures).toEqual([
      expect.objectContaining({ rule: "outside-viewport", slots: ["chat"] }),
    ]);
  });

  it("fails missing, duplicate and unknown slot boxes naming the slot", () => {
    const missing = verdict(
      "/dev/slots",
      facts({ boxes: slotBoxes().filter((box) => box.slot !== "chat") }),
    );
    expect(missing.failures).toEqual([
      expect.objectContaining({ rule: "missing-slot", slots: ["chat"] }),
    ]);

    const duplicate = verdict(
      "/dev/slots",
      facts({
        boxes: [
          ...slotBoxes(),
          { slot: "chat", rect: { x: 600, y: 600, width: 100, height: 100 } },
        ],
      }),
    );
    expect(duplicate.failures).toEqual([
      expect.objectContaining({
        rule: "duplicate-slot",
        slots: ["chat"],
        query: "/dev/slots",
      }),
    ]);

    const unknown = verdict(
      "/dev/slots",
      facts({
        boxes: [
          ...slotBoxes(),
          { slot: "bogus", rect: { x: 600, y: 600, width: 100, height: 100 } },
        ],
      }),
    );
    expect(unknown.failures.map((failure) => [failure.rule, failure.slots])).toEqual([
      ["unknown-slot", ["bogus"]],
    ]);
  });

  it("fails a slot above max(--map-viewport-top, --banner-slot-h), with EPS slack", () => {
    const above = verdict(
      "/dev/slots",
      facts({ boxes: slotBoxes({ chat: { x: 10, y: 112, width: 100, height: 100 } }) }),
    );
    expect(above.failures).toEqual([
      expect.objectContaining({ rule: "above-top-clearance", slots: ["chat"] }),
    ]);
    // 114 - EPS(1.5) = 112.5 is the exact boundary.
    expect(
      rules(
        "/dev/slots",
        facts({ boxes: slotBoxes({ chat: { x: 10, y: 112.5, width: 100, height: 100 } }) }),
      ),
    ).toEqual([]);
    // An open banner raises the limit to --banner-slot-h (140px).
    const underBanner = verdict(
      "/dev/slots?banner=1",
      facts({
        bannerSlotCss: "140px",
        boxes: slotBoxes({ chat: { x: 10, y: 130, width: 100, height: 100 } }),
      }),
    );
    expect(underBanner.failures).toContainEqual(
      expect.objectContaining({ rule: "above-top-clearance", slots: ["chat"] }),
    );
    expect(rules("/dev/slots", facts({ viewportTopCss: "auto" }))).toContain(
      "unresolved-top-clearance",
    );
  });

  it("fails a slot covering the hand dock and an unresolved --hand-dock-clear", () => {
    // Bottom 1030 > 1080 - 54 + 1.5 = 1027.5.
    const covers = verdict(
      "/dev/slots",
      facts({ boxes: slotBoxes({ chat: { x: 10, y: 950, width: 100, height: 80 } }) }),
    );
    expect(covers.failures).toEqual([
      expect.objectContaining({ rule: "covers-hand-dock", slots: ["chat"] }),
    ]);
    // The exact boundary (bottom 1027.5) passes.
    expect(
      rules(
        "/dev/slots",
        facts({ boxes: slotBoxes({ chat: { x: 10, y: 947.5, width: 100, height: 80 } }) }),
      ),
    ).toEqual([]);
    expect(rules("/dev/slots", facts({ handDockClearCss: "auto" }))).toContain(
      "unresolved-hand-dock-clearance",
    );
  });

  it("fails a slot under the open Activity rail, and requires a positive --activity-w", () => {
    const railFacts = (x: number) =>
      facts({
        activityWCss: "380px",
        boxes: slotBoxes({ chat: { x, y: 120, width: 100, height: 100 } }),
      });
    // Right 1541.6 > 1920 - 380 + 1.5 = 1541.5.
    const covers = verdict("/dev/slots?activity=1", railFacts(1441.6));
    expect(covers.failures).toEqual([
      expect.objectContaining({ rule: "covers-activity-rail", slots: ["chat"] }),
    ]);
    // At the EPS boundary (right 1541.5) it passes.
    expect(rules("/dev/slots?activity=1", railFacts(1441.5))).toEqual([]);
    // Closed rail: the rail probe is ignored.
    expect(
      rules(
        "/dev/slots",
        facts({
          activityWCss: "auto",
          boxes: slotBoxes({ chat: { x: 1441.6, y: 120, width: 100, height: 100 } }),
        }),
      ),
    ).toEqual([]);
    // Open rail with an unresolved or zero width must fail, not pass vacuously.
    for (const css of ["auto", "0px", null]) {
      expect(rules("/dev/slots?activity=1", facts({ activityWCss: css }))).toContain(
        "unresolved-activity-clearance",
      );
    }
  });

  it("fails overlapping coexisting slots; allows EXCLUSIVE_SLOT_PAIRS and decision over DECISION_MAY_COVER", () => {
    // chat moved onto game-state's base box (10, 360): they can coexist, so this overlaps.
    const overlap = verdict(
      "/dev/slots",
      facts({ boxes: slotBoxes({ chat: { x: 10, y: 360, width: 100, height: 100 } }) }),
    );
    expect(overlap.failures).toEqual([
      expect.objectContaining({ rule: "overlap", slots: ["game-state", "chat"] }),
    ]);
    // Exclusive pair action + phase (never open together): allowed.
    expect(
      rules(
        "/dev/slots",
        facts({ boxes: slotBoxes({ phase: { x: 130, y: 120, width: 100, height: 100 } }) }),
      ),
    ).toEqual([]);
    // decision may cover DECISION_MAY_COVER (action).
    expect(
      rules(
        "/dev/slots",
        facts({
          boxes: slotBoxes({ decision: { x: 130, y: 120, width: 100, height: 100 } }),
        }),
      ),
    ).toEqual([]);
    // But not a slot outside DECISION_MAY_COVER (chess-clock's base box).
    const onClock = verdict(
      "/dev/slots",
      facts({
        boxes: slotBoxes({
          decision: { x: 250, y: 360, width: 100, height: 100 },
        }),
      }),
    );
    expect(onClock.failures).toEqual([
      expect.objectContaining({ rule: "overlap", slots: ["decision", "chess-clock"] }),
    ]);
  });

  it("fails the decision frame below --slot-decision-min with EPS slack; rejects unresolved probes", () => {
    // 720 - EPS(1.5) = 718.5 is the boundary (available 1412, not edge-clamped).
    expect(rules("/dev/slots", facts({ decisionFrameWidth: 718.5 }))).toEqual([]);
    const below = verdict("/dev/slots", facts({ decisionFrameWidth: 718.4 }));
    expect(below.failures).toEqual([
      expect.objectContaining({ rule: "decision-below-minimum", slots: ["decision"] }),
    ]);
    expect(below.decisionMinEdgeClamped).toBe(false);
    expect(rules("/dev/slots", facts({ decisionMinCss: "auto" }))).toContain(
      "unresolved-decision-minimum",
    );
    expect(rules("/dev/slots", facts({ decisionFrameWidth: null }))).toContain(
      "unresolved-decision-minimum",
    );
  });

  it("edge-clamps only below --slot-decision-min - EPS and still requires the available width", () => {
    // available = 1428 - 16 = 1412 >= 720 - 1.5, so a narrow frame is not edge-clamped.
    expect(verdict("/dev/slots", facts({ decisionFrameWidth: 700 })).decisionMinEdgeClamped).toBe(
      false,
    );
    // available 700 < 718.5 is edge-clamped; the frame must still fill availableWidth - EPS.
    const shortFacts = (decisionFrameWidth: number) =>
      facts({ slotEdgeCss: "16px", centreEndCss: "716px", decisionFrameWidth });
    expect(verdict("/dev/slots", shortFacts(698.5))).toEqual({
      failures: [],
      decisionMinEdgeClamped: true,
    });
    const tooShort = verdict("/dev/slots", shortFacts(698.4));
    expect(tooShort.decisionMinEdgeClamped).toBe(true);
    expect(tooShort.failures).toEqual([
      expect.objectContaining({ rule: "decision-below-minimum", slots: ["decision"] }),
    ]);
    // Available exactly --slot-decision-min - EPS (718.5) does not trigger the exception.
    const atThreshold = verdict(
      "/dev/slots",
      facts({ centreEndCss: "734.5px", decisionFrameWidth: 718.5 }),
    );
    expect(atThreshold.decisionMinEdgeClamped).toBe(false);
    expect(atThreshold.failures).toEqual([]);
  });
});

describe("evaluateDecisionEdgeClampDrift (T-0741)", () => {
  it("passes when the clamped set equals the expected set (order-independent)", () => {
    expect(EXPECTED_DECISION_MIN_EDGE_CLAMP).toEqual([
      "1280x720 /dev/slots?activity=1",
      "1280x720 /dev/slots?banner=1&activity=1",
    ]);
    expect(evaluateDecisionEdgeClampDrift(EXPECTED_DECISION_MIN_EDGE_CLAMP)).toEqual({
      ok: true,
      drifted: [],
    });
    expect(
      evaluateDecisionEdgeClampDrift([...EXPECTED_DECISION_MIN_EDGE_CLAMP].reverse()),
    ).toEqual({ ok: true, drifted: [] });
  });

  it("reports one unexpected combo with its viewport and query split out", () => {
    const result = evaluateDecisionEdgeClampDrift([
      ...EXPECTED_DECISION_MIN_EDGE_CLAMP,
      "1366x768 /dev/slots?activity=1",
    ]);
    expect(result.ok).toBe(false);
    expect(result.drifted).toHaveLength(1);
    expect(result.drifted[0]).toMatchObject({
      viewport: "1366x768",
      query: "/dev/slots?activity=1",
      kind: "unexpected",
    });
    expect(result.drifted[0]?.detail).toContain(
      "1366x768 /dev/slots?activity=1 used the decision-minimum viewport edge-clamp exception but is not in the expected set",
    );
  });

  it("reports a missing expected combo and both kinds when sets diverge both ways", () => {
    const onlyOne = evaluateDecisionEdgeClampDrift([
      "1280x720 /dev/slots?activity=1",
    ]);
    expect(onlyOne.ok).toBe(false);
    expect(onlyOne.drifted).toHaveLength(1);
    expect(onlyOne.drifted[0]).toMatchObject({
      viewport: "1280x720",
      query: "/dev/slots?banner=1&activity=1",
      kind: "missing",
    });
    expect(onlyOne.drifted[0]?.detail).toContain(
      "expected 1280x720 /dev/slots?banner=1&activity=1 to use the decision-minimum viewport edge-clamp exception, but it did not",
    );

    const bothWays = evaluateDecisionEdgeClampDrift(
      ["1920x1080 /dev/slots"],
      ["1280x720 /dev/slots?activity=1"],
    );
    expect(bothWays.drifted.map((drift) => [drift.kind, drift.viewport, drift.query])).toEqual([
      ["unexpected", "1920x1080", "/dev/slots"],
      ["missing", "1280x720", "/dev/slots?activity=1"],
    ]);

    // An empty set drifts against the default expected set (both expected combos missing).
    const none = evaluateDecisionEdgeClampDrift([]);
    expect(none.ok).toBe(false);
    expect(none.drifted.map((drift) => drift.kind)).toEqual(["missing", "missing"]);
  });
});
