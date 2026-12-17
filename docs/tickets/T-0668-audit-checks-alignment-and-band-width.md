---
id: T-0668
title: Window audit flags misaligned text in a row, unequal side insets and part-width banners
status: open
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
