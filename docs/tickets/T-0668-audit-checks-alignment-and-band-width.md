---
id: T-0668
title: Window audit flags misaligned text in a row, unequal side insets and part-width banners
status: done
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

The screenshot audits catch the defects the user saw by eye: two texts or a text and an icon in one row that are
not on the same centre line, a box whose content sits closer to one side than the other, and a banner meant to
span the screen that covers only part of it. Each shows up as a finding in the sidecar JSON, so the designer
passes (T-0672, T-0673; T-0669 superseded 2026-12-17) and later re-sweeps (T-0574) have a list instead of guessing.

## Context

- User report 2026-12-16: "teksty są niesymetrycznie w boxach, rozjechane, jedno niżej - i to widać wszędzie".
- Today the audits check only overflow, tiny text, clipped buttons, covered/centred window
  (`frontend/e2e/audit/windowChecks.ts:1-21`, tests `windowChecks.test.ts`); none compare siblings
  (explore 2026-12-16). Runners: `frontend/e2e/audit/windows.audit.ts`, `shell.audit.ts`;
  commands `npm run e2e:windows`, `npm run e2e:shell` (isolated :8100/:5273).
- Pure verdict helpers live in `windowChecks.ts`; the browser side collects rects; keep that split.
- Definitions to implement (tolerances in px, named constants):
  - row misalignment: inside a flex/grid row (computed `display` flex/grid, `flex-direction: row`), direct children
    whose text/icon boxes' vertical centres differ by more than 2 px when the row uses `align-items: center`, or
    whose first-line baselines differ by more than 2 px otherwise; ignore hidden and zero-size nodes;
  - side inset: for buttons, chips, notices and dialog headers, |left inset - right inset| of the content box > 4 px
    (border included) without a meaningful asymmetric element (close button, icon column) - report, never fail;
  - banner width: elements with `role="status"`/`alert` or `data-audit-band` that are meant full width cover less
    than 95 % of the map viewport width.
- T-0665 also edits `windows.audit.ts` (invasion selector) - run after it.

## Steps

1. `frontend/e2e/audit/windowChecks.ts` - pure verdict functions for the three checks.
2. `frontend/e2e/audit/windowChecks.test.ts` - fixtures for pass/fail of each check.
3. `frontend/e2e/audit/windows.audit.ts`, `frontend/e2e/audit/shell.audit.ts` - collect the rects in the page, write
   findings to the sidecars as warnings (do not fail the run).
4. `frontend/src/domains/game-shell/components/KeyMoments/PhaseSweep.tsx` - add `data-audit-band` on the band
   (attribute only).

## Done when

- `windowChecks.test.ts` covers each check both ways; `npm run e2e:windows` writes the new findings into sidecars.
- `### Anti-vacuity`: each verdict test fails if the check is removed.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/audit src/domains/game-shell/components/KeyMoments
npx vitest --run e2e/audit
npm run e2e:windows
```

## Out of scope

- Fixing the findings (T-0669 and later), pixel diffing, any CSS change.

## Result

Changed files:

- `frontend/e2e/audit/windowChecks.ts` - pure verdicts `evaluateRowAlignment`, `evaluateSideInsets`,
  `evaluateBannerWidths` + constants/tolerances (`ROW_ALIGN_TOLERANCE_PX = 2`,
  `SIDE_INSET_TOLERANCE_PX = 4`, `BANNER_MIN_WIDTH_RATIO = 0.95`, `ROW_ITEM_MAX_HEIGHT_PX = 64`).
  The row check only judges single-line inline rows: skips wrapped/column containers, hidden/zero-size/empty
  items, page/region containers, content blocks (`container`), items taller than 64 px, and children without a
  shared vertical line (stacked lists / separate grid rows).
- `frontend/e2e/audit/windowChecks.test.ts` - 56 tests; T-0668 adds 19 case groups for the three checks,
  including the attempt-2 false-positive shapes from the sample shot - page regions, section label vs content
  block, Battle title vs actions block, wrapped/column/stacked lists, wrapped grid/empty track squares - plus
  the two true positives `tradeGoodsContainer` 3.2 px and `commoditiesContainer` 2.4 px.
- `frontend/e2e/audit/windows.audit.ts`, `frontend/e2e/audit/shell.audit.ts` - page-wide collection of row,
  side-inset and band facts; findings written to each sidecar as top-level `warnings` (never part of the
  failing `checks`). Row collection batches baseline probes (one write/read/restore pass) to keep the game page
  sweep fast; flex wrapping containers are skipped, grids are split per visual line; leaf items are flagged
  as region/container/empty.
- `frontend/src/domains/game-shell/components/KeyMoments/PhaseSweep.tsx` - `data-audit-band=""` on the band
  (attribute only).
- `docs/tickets/T-0668-audit-checks-alignment-and-band-width.md` - status/result.

QA (frontend/):

- `npx tsc --noEmit -p tsconfig.app.json` - passed (no output).
- `npx eslint e2e/audit src/domains/game-shell/components/KeyMoments` - passed (no output).
- `npx vitest --run e2e/audit` - 56 passed.
- `npx vitest --run src/domains/game-shell/components/KeyMoments` - 285 passed (extra check after the
  PhaseSweep attribute change).
- `E2E_BACKEND_PORT=8110 E2E_FRONTEND_PORT=5283 npm run e2e:windows` - passed: 559 passed (49.1m), gallery
  `276 keys / 537 saves / 405 with findings`. Sidecars regenerated with `warnings`.
  Note: the final run's terminal printed Vite transform errors for `src/entities/lore/dsCardLore.ts` from a
  concurrent edit outside this ticket's scope; all 559 tests still passed and sidecars were written.

Sidecar warning counts (final full sweep):

- Windows: 1074 sidecars, 548 with warnings - `row-misalignment` 8934, `side-inset` 19535,
  `banner-width` 0.
  - Top row-misalignment: `div._tradeGoodsContainer "0"` (1352), `div._head "Other points"` (543),
    `div._commoditiesContainer` variants (388/337/327/285/186), `div._track "12345678910"` (327),
    `p._hintPassed "Action done. Press End turn."` (260), `button.vtzt_46 "Negotiate Trade Routes..."` (190).
  - Top side-inset: `div "Antimass Deflectors"` (751), `div "Neural Motivator"` (575),
    `div "Sarween Tools"` (443), `div._plate "3Politics"` (441), `div._plate "1Leadership"` (423),
    `div._plate "4Construction"` (399), `div._plate "2Diplomacy"` (382).
- Shell: 66 sidecars, 39 with warnings - `side-inset` 207, `row-misalignment` 38, `banner-width` 0.
  - Top side-inset: `button "Faction for seat 1: No faction yet"` (12), `span._fleetChip "1Space Dock"` (9).

Sample shot (`fuzz_reports/windows/shots/flows/activeCombat-ground.DONE-e2162157__tests-factions-test_flows_bastion.py-test_liberate_readies_t-6cc432f1-gw3-20__1366.json`):
35 warnings (12 row-misalignment, 23 side-inset). Example warnings:

1. [row-misalignment] `div._tradeGoodsContainer "0"`: vertical centres of `p._text "0"` and `img._tradeGoodsImage` differ by 3.2px
2. [row-misalignment] `div._commoditiesContainer "0/2"`: vertical centres of `p._text "0/2"` and `img._commoditiesImage` differ by 2.4px
3. [row-misalignment] `div._tradeGoodsContainer "0"`: vertical centres differ by 3.2px (second instance)
4. [row-misalignment] `div._commoditiesContainer "0/4"`: vertical centres differ by 2.4px
5. [row-misalignment] `div._track "12345678910"`: first-line baselines of two `div._square` cells differ by 7.8px
6. [row-misalignment] `button._unstyled "Negotiate Trade Routes…"`: first-line baselines of `span._text` and `span._cell` differ
7. [row-misalignment] `div._head "Other points"`: first-line baselines of `span._title` and `span._seat` differ by 19.3px
8. [row-misalignment] `div._denseGrid "46368"`: first-line baselines of two `div._denseCell` differ by 3px
9. [row-misalignment] `div._denseGrid "47268"`: first-line baselines of two `div._denseCell` differ by 3px
10. [row-misalignment] `p._hintPassed "Action done. Press End turn."`: first-line baselines of `span` and `svg` differ by 3px

(plus 23 `side-inset` warnings on the shot, e.g. tech/plate boxes with asymmetric content insets).

### Anti-vacuity

Each verdict condition was temporarily disabled in `windowChecks.ts` with the edit tool, the verdict tests run,
then the line restored:

- `evaluateRowAlignment` condition guarded with `&& false` -> `npx vitest --run e2e/audit -t evaluateRowAlignment`
  failed 3 tests (`expected [] to have a length of 1 but got +0` at the centre/baseline/centre-only assertions);
  restored -> 56 passed.
- `evaluateSideInsets` condition guarded with `&& false` -> `-t evaluateSideInsets` failed 2 tests; restored -> green.
- `evaluateBannerWidths` condition guarded with `&& false` -> `-t evaluateBannerWidths` failed 2 tests; restored -> green.

Open questions: none. Known heuristic limits: wrapped/grid rows are split per visual line and leaf-only; a few
grid/track shapes still appear among the row-misalignment offenders (see sample items 5, 8, 9) for the surface
passes to judge.

### Attempt 2 - narrowed row check

Orchestrator feedback: first row implementation warned 82898 times on false positives (page regions, labels vs
content blocks, lists/tracks). Narrowed as described above (single-line flex/grid rows, leaf items, 64 px cap,
skip regions/blocks/empty/stacked lines), added unit tests for each false-positive shape and both true positives,
and reran the full sweep on ports 8110/5283 (559 passed). Row findings dropped to 8934 across the sweep (35
warnings on the sample shot: 12 row + 23 side-inset).

### Attempt 3 - reviewer fixes (CHANGES_REQUESTED, last rework round)

Applied identically in `windows.audit.ts` and `shell.audit.ts`:

1. Row check: removed the synthetic `wrapped`/`column` flags from the pure verdict; unit tests now feed the
   per-line-split shapes the collectors emit (`RowFact` per visual line). Grid line splitting now groups by top
   edge (8px tolerance) instead of vertical overlap, so a row-spanning grid icon (the scene-header svg with
   `grid-row: span 2` next to the row-2 small "301 · Ordinian/Revelation" text) stays on line 1 and is never
   compared with row-2. Equal-size full-height grid cells (height >= 40 px: 64 px VP track `_square`, 46 px
   denseGrid `_denseCell`) are skipped by the verdict, since their boxes are cells not text boxes; tradeGoods
   (3.2 px) / commodities (2.4 px) still warn (unit tests cover both).
2. Side inset: dropped the `text(child).length > 0` skip; exemption now covers any direct child containing one
   svg/img, any absolutely positioned direct child, and a flex/grid row whose first/last element child is a
   disc/icon on the low-padding side (StrategyCard `_plate` `padding: 0 14px 0 4px`). Implemented as pure
   `isSideInsetExempt` with unit tests both ways (exempt vs offender, low vs high side, row vs non-row).
   Removed `[role='status'] > *` / `[role='alert'] > *` from `INSET_SELECTOR` in both collectors.
3. Banner width: both sidecar writers now persist `band_count` (`warnings` sidecars). PhaseSweep's band lives
   1.6 s after a phase change, so an at-rest save shot never catches it; instead a designated shot mounts a
   full-width `[data-audit-band]` fixture (same attribute/selector path as PhaseSweep, removed before the
   screenshot) to prove collection: windows `official/phase-strategy-*__1920.json` shots have `band_count: 1`
   each, shell `menu__1920.json` has `band_count: 1`, all with zero banner-width warnings.

QA (this attempt):

- `npx tsc --noEmit -p tsconfig.app.json` - passed (no output).
- `npx eslint e2e/audit src/domains/game-shell/components/KeyMoments` - passed (no output).
- `npx vitest --run e2e/audit` - 59 passed.
- Sample shot `fuzz_reports/windows/shots/flows/activeCombat-ground.DONE-e2162157__tests-factions-test_flows_bastion.py-test_liberate_readies_t-6cc432f1-gw3-20__1366.json`:
  **14 warnings (7 row-misalignment, 7 side-inset, 0 banner-width/band_count 0)**, down from 35 in attempt 2.
  Sample of warnings:
  1. `div._tradeGoodsContainer "0"`: vertical centres of `p._text "0"` and `img._tradeGoodsImage` differ by 3.2px
  2. `div._commoditiesContainer "0/2"`: vertical centres of `p._text "0/2"` and `img._commoditiesImage` differ by 2.4px
  3. `div._tradeGoodsContainer "0"`: vertical centres differ by 3.2px (second instance)
  4. `div._commoditiesContainer "0/4"`: vertical centres differ by 2.4px
  5. `button._unstyled "Discover Lost Outposts…"`: first-line baselines of `span._text` and `span._cell` differ
  6. `button._unstyled "Negotiate Trade Routes…"`: first-line baselines of `span._text` and `span._cell` differ
  7. `p._hintPassed "Action done. Press End turn."`: first-line baselines of `span` and `svg` differ by 3px
  8. `button "Your cards"`: left inset 7px vs right inset 13px (Δ 6px)
  9. `div "Raise the Standard · from bastion"`: left inset 4px vs right inset 18px (Δ 14px)
  10. `div "Prove Endurance (not scored)"`: left inset 13px vs right inset 8px (Δ 5px)
- `E2E_BACKEND_PORT=8110 E2E_FRONTEND_PORT=5283 npm run e2e:shell` - 22 passed (9.4m); gallery 22 screens /
  66 shots / 0 with findings. Sidecars: 66, 21 with warnings (side-inset 21, row-misalignment 24,
  band_count 1 on `menu__1920.json`).
- `E2E_BACKEND_PORT=8110 E2E_FRONTEND_PORT=5283 npm run e2e:windows` - 559 passed (47.2m); gallery 276 keys /
  537 saves / 404 with findings. Sidecars: 1074, 554 with warnings - row-misalignment 6715 (was 8934),
  side-inset 5431 (was 19535), banner-width 0, band_count 2 (the two official `phase=strategy` 1920 fixture
  shots). Top row offenders: `div._tradeGoodsContainer "0"` (1362), `div._commoditiesContainer` variants
  (388/344/332/294), `p._hintPassed "Action done. Press End turn."` (264), `button._unstyled` rows (218/204).
  Top side-inset: `div "Antimass Deflectors"` (767), `div "Neural Motivator"` (588), `div "Sarween Tools"`
  (450), `div "Plasma Scoring"` (354), `div "Military Support · from sol"` (224), `div "War Funding · from
  letnev"` (204).
- Known transient terminal noise: Vite logged a `dsCardLore.ts` transform error from a concurrent out-of-scope
  edit near the end of the windows run; all 559 tests passed and tsc/eslint were re-run green after.

