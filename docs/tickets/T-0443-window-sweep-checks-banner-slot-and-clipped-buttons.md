---
id: T-0443
title: Window sweep fails on a covered banner slot, a stacked decision window and a clipped action button
status: done
owner: builder
scope: frontend
created: 2026-12-12
---

## Goal

The automatic window sweep catches the layout defects the eye review found, so they cannot come back silently:
a reaction / held-play banner that is covered or not in the top slot, two decision windows visibly stacked, and
an action button cut by its window's edge.

## Context

- Sweep: `frontend/e2e/audit/windows.audit.ts` - `inspectWindows():165` (markers `:167-174` incl.
  `[data-reaction-banner]`, `[role=dialog]`), checks `:274 visible`, `:285 in-viewport`, `:302 enabled-action`,
  `:314 accessible-name`, `:336 visible-title`, `:347-376 not-covered` (another decision window on top is
  `stacked`, info only, `:342-358`), `:409-418 no-tiny-font` / `no-clipped-text`; push before `:420 return`;
  aggregate in `verdict():667-701`.
- Layout rule 2026-12-09: T-0433. Top slot = under `--map-viewport-top`.
- Findings motivating it: items 1-3, N2, N6, N7, N10 (`docs/audit/2026-12-09/WINDOWS_REVIEW.md`).
- Sheets script: `scripts/playtest_sheets.py` / sweep report readers - check they list new check names.

## Steps

1. `banner-top-slot`: a visible `[data-reaction-banner]` has its top within `--map-viewport-top + 40px` and is not
   covered (elementFromPoint at its centre and its buttons) - fail otherwise.
2. `stacked` becomes a fail when both windows are decision dialogs and the lower one's header is still visible
   (it should be minimised to a pill).
3. `no-clipped-button`: every enabled button inside a decision window has its full rect inside the window's
   visible (scroll-clipped) box, or the window scrolls to it - fail when cut.
4. Keep check names stable; document them in the file header (`:10-13`).
5. Unit-test any pure helper you extract (vitest next to it); the e2e run itself is the T-0294 re-run, not this
   ticket.

## Done when

- `npx tsc` and eslint green on the e2e folder; helper tests green; a local smoke of 2-3 sweep keys shows the new
  checks in the output.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/audit
npx vitest --run e2e/audit
```

(If vitest does not pick up `e2e/audit`, run the helper test file path directly and note it.)

## Out of scope

- Fixing the layouts (T-0434..T-0438). Running the full sweep.

## Result

Changed files:

- `frontend/e2e/audit/windows.audit.ts` — three new checks plus the file-header documentation:
  - `banner-top-slot` (page-level in `verdict()`): every visible `[data-reaction-banner]` — collected
    page-wide in `inspectWindows`, so a banner nested in a full-screen window (council status row)
    is not dropped by the outermost-roots filter — must start at or above
    `--map-viewport-top + 40px` (measured with a probe element resolving the `calc()` to px) and be
    uncovered at its centre and at each of its enabled buttons (`elementFromPoint`).
  - `stacked` (per window): fails when another decision dialog covers this window at its centre /
    primary action and this window's header is still visible (intersects the viewport, not fully
    behind the covering rect) — it should be minimised to a pill. Decision dialogs = roots matching
    `[data-fullscreen-overlay]`, `[data-phase-window]`, `[data-decision-zone]` or `[role='dialog']`
    (banner slot and strategy table excluded). `not-covered` is unchanged.
  - `no-clipped-button` (per window): every enabled button's full rect must lie inside the window's
    visible box (window rect ∩ viewport ∩ ancestors up to the window that clip), or a scrollable
    ancestor between button and window can scroll it into view.
  - Architecture: the browser half only collects plain facts (rects/probes) because a function given
    to `page.evaluate` is serialised without closures; `finalizeReport()` judges them in Node.
- `frontend/e2e/audit/windowChecks.ts` (new) — the pure geometry verdicts (`evaluateBannerTopSlot`,
  `evaluateStacked`, `evaluateClippedButtons`, `isRectInside`, `rectsIntersect`).
- `frontend/e2e/audit/windowChecks.test.ts` (new) — 18 vitest tests next to the helper.
- `scripts/window_sheets.py` checked read-only: `_failed_checks` (:147-161) collects failed check
  names dynamically from the sidecars, so the new names need no reader change (sheet-level
  `banner-top-slot` is picked up; per-window `stacked` / `no-clipped-button` too).

### Anti-vacuity

Temporarily broke the helper (`isRectInside` forced `true`, banner slot test forced `true`; edits
restored afterwards, no git commands used):

- `npx vitest --run e2e/audit/windowChecks.test.ts` with the breaks: **5 failed, 13 passed** —
  e.g. `evaluateClippedButtons > fails a button cut by the window's bottom edge`: 
  `AssertionError: expected true to be false` at `windowChecks.test.ts:157`.
- Restored: **18 passed** (1 file), and green again after the mid-run server restart.

QA (in `frontend/`, final runs):

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0.
- `npx tsc --noEmit -p tsconfig.node.json` (covers `e2e/`) — exit 0. (Mid-session runs failed only on
  parallel-tree files outside this ticket — `playtest.playtest.ts`, `describeActivity.tsx` — since fixed
  by their owners; zero errors ever pointed at this ticket's files.)
- `npx eslint e2e/audit/windows.audit.ts e2e/audit/windowChecks.ts e2e/audit/windowChecks.test.ts` — no issues.
- `npx vitest --run e2e/audit/windowChecks.test.ts` and `npx vitest --run e2e/audit` — 18/18 passed.
- Smoke (single-key token runs, not the full sweep): `AUDIT_ONLY=053ee3ca` — 6 saves passed (1.8m);
  sidecars show `stacked: true`, `no-clipped-button: true`. `AUDIT_ONLY=heldPlay-5341704b` — the run was
  interrupted by a server restart after the official saves were written; their sidecars show the new
  check firing on the real defect: `banner-top-slot` FAIL, "Sabotage window: banner top 685px/701px is
  below the top slot (--map-viewport-top 114px + 40px)" (the N10 floating banner), with `stacked` /
  `no-clipped-button` passing on the same windows.

Skipped: the full window sweep and gallery rebuild (T-0294 re-run, per ticket). Open questions: none.

### Attempt 2

Rework after review (CHANGES_REQUESTED). Same check names; no smoke re-run (pure-helper tests preferred).

1. **In-row banners**: `BannerFact` now carries `inRow` (`banner.hasAttribute("data-in-row")`,
   windows.audit.ts banner collection) and `evaluateBannerTopSlot` skips the position test for
   in-row banners (portaled into a window's offered row — the Council `statusRow`) while keeping
   the not-covered test; docstrings updated. Re-check of the Attempt-1 smoke: the 685/701px
   failures were **genuine floating banners, not the in-row case** — their sidecars show the
   Sabotage banner as its own root (`marker: [data-reaction-banner]`, no Council window in the
   windows list), i.e. the N10 floating held-play banner. The in-row exemption is for Council saves.
2. **`stacked` fullscreen exemption**: `finalizeReport` now passes
   `{ isDecisionDialog, isFullscreenOverlay }`; a full-screen overlay as the lower window is
   exempt (a modal over the Council is normal layering; only the Decisions panel collapses).
   A normal dialog below a covering full-screen overlay still fails.
3. **`no-clipped-button` axis/binding logic**: `ButtonClipFact.scrollableToReveal` replaced by
   per-axis `revealableX`/`revealableY`. The browser walk now starts `clipRect` at the viewport
   and intersects only ancestors that actually clip; per cut edge it finds the binding clipper
   (outermost ancestor whose edge equals the clip edge) and judges revealability only for that
   ancestor, only on that axis — requiring `overflow: auto|scroll` on the axis, a real scroll
   range, no `position: sticky` between button and clipper (the status panel's sticky finish
   bar), and scroll geometry that can bring the button fully into the clipper's box. The helper
   fails a button cut on an axis that axis cannot reveal (N6 shape covered by test).
4. **Nits**: clipped-button candidates now include `[role='button']` and `a[href]`;
   `clipRect` starts from the viewport (above); `--map-viewport-top` is parsed in Node by the
   new pure `parseViewportTopPx` from the probe's raw computed `top`, and the probe no longer
   uses a `0px` fallback — an unresolved var computes to `auto` → "could not resolve", not 0px.

Tests: 26 in `windowChecks.test.ts` (8 new/changed: in-row exempt-but-covered, viewport-top
parsing incl. `auto`→null, fullscreen-lower exempt + normal-dialog-below-fullscreen still fails,
axis-specific revealability incl. the N6 shape and both-axes cut).

#### Anti-vacuity (Attempt 2)

Temporarily reverted all three new behaviours in `windowChecks.ts` only (in-row branch disabled,
fullscreen exemption disabled, axis check replaced by the old any-axis leniency; edits restored):

- Broken run: **5 failed, 21 passed** — exactly the new tests: in-row exemption, fullscreen-lower
  exemption, and the three axis-revealability tests (N6 shape, side-cut/Y-only, both-axes).
- Restored run: **26 passed**. `npx tsc --noEmit -p tsconfig.node.json` exit 0;
  `npx eslint e2e/audit/windows.audit.ts e2e/audit/windowChecks.ts e2e/audit/windowChecks.test.ts`
  no issues.

Note: the binding-clipper/sticky selection lives in the browser half of `inspectWindows` and is
covered by tsc/eslint only; the T-0294 full sweep re-run exercises it against the real DOM.
