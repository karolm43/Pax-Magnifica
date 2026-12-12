---
id: T-0443
title: Window sweep fails on a covered banner slot, a stacked decision window and a clipped action button
status: open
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
