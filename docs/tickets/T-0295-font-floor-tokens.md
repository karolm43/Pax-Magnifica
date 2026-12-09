---
id: T-0295
title: No UI text under 12 px - raise the small type roles of the design system
status: done
owner: designer
scope: frontend
created: 2026-12-09
---

## Goal

Players read every label, caption and badge without leaning in: no text in the UI is smaller than 12 px at the
default browser size. This ticket raises the three small type roles that today sit at 9, 10 and 11 px and keeps the
hierarchy readable through weight, tracking, case and colour instead of size. The per-window fixes follow in
T-0296..T-0298, the guard in T-0299.

## Context

- User decision 2026-12-09: change the font globally - minimum 12 px for UI text everywhere, not only in the
  decision windows.
- Finding: `docs/audit/2026-12-09/WINDOWS.md` Findings 1 - text under 12 px on 870 of 928 screens (11 px help
  icons, `vs`, `Primary`; 10 px `Status phase`, step counters; 11.5 px production counters; 9 px card-cost badges).
- Type roles: `frontend/src/styles/typography.css:29-45` - `--text-micro` 0.5625rem (9), `--text-label` 0.625rem
  (10), `--text-meta` 0.6875rem (11), `--text-data` 0.75rem (12), `--text-body` 0.8125rem (13). The header
  comment (`:17-20`) calls the 9-12 px band deliberate; that decision is now reversed.
- About 216 places read `var(--text-micro|--text-meta|...)`; changing the tokens fixes them all without editing them.
- Design-system literals under 12 px: `frontend/src/ds/ds.module.css:85` (`.control_xs` 11px), `:88`
  (`.control_lg` 11px), `:272` (`.toggleChipMark` 11px), `:273` (`.toggleChipDesc` 11px), `:282`
  (`.control_xs .segment` 11px); fallbacks `var(--text-meta, 11px)` at `:263`, `:289`, `:290`, `:355`.
  `frontend/src/ds/tokens.css:137` `--ds-fz-xs` is already 0.75rem.
- Hard-coded sizes in domain files (≈255 lines in 86 files) are NOT this ticket: T-0296 / T-0297 / T-0298.
- Exempt by the user-approved rule (also used by T-0296..T-0299): text drawn in the zoomable map world (it
  scales with the zoom), `pages/Dev*` pages, and text baked into an image. A kept literal carries
  `/* font-floor-exempt: <reason> */` on the same line.

## Steps

1. `frontend/src/styles/typography.css` - `--text-micro`, `--text-label`, `--text-meta` become 0.75rem; keep the
   names (no rename across 216 call sites). Rewrite the header comment and the role comments: 12 px is the floor;
   `label` = uppercase + tracked, `meta` = low-ink colour, `micro` = bold numerals in tight badges - hierarchy by
   weight, tracking, case and colour.
2. `frontend/src/ds/ds.module.css` - the literals listed in `## Context` go to `var(--text-data)` (or larger) and
   the `11px` fallbacks to `12px`. Where a control grows, keep its height token and let padding absorb it.
3. Check the design-system surfaces at 1366x768 (`/dev/ui` page, `frontend/src/pages/DevUiPage.tsx`) - no text
   overflows its control; fix inside `frontend/src/ds/**` only.

## Done when

- `--text-micro`, `--text-label`, `--text-meta` are 0.75rem; no `font-size` under 12 px left in `frontend/src/ds/`.
- Buttons, segments, chips and switches in `/dev/ui` show no clipped or overflowing text at 1366x768.
- Existing tests stay green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds
npx vitest --run src/ds
npm run build
```

## Out of scope

- Domain CSS / TSX with hard-coded sizes (T-0296..T-0298), the guard (T-0299), the screenshot sweep (T-0294).
- Changing `--text-data` and larger roles, font families or weights.
- Trailer files (`frontend/trailer/**`, `docs/trailer/**`).

## Progress

- Done: steps 1-2 (typography.css tokens + comments; ds.module.css literals/fallbacks, `.code` floored with `max()`).
- Done: guard test `frontend/src/ds/fontFloor.test.ts`; tsc, eslint src/ds, vitest src/ds (36), build, vitest
  src/domains (280 files / 1869 tests) all green.
- Done: `/dev/ui` check on port 5391 (in-app browser), server stopped. Result written.

## Result

Files:
- `frontend/src/styles/typography.css` - `--text-micro/--text-label/--text-meta` 0.75rem (names kept); header and
  role comments rewritten: 12 px floor, hierarchy by bold numerals (micro), uppercase + tracking (label), low-ink
  colour (meta); exemptions listed.
- `frontend/src/ds/ds.module.css` - `.control_xs`, `.control_lg`, `.toggleChipMark`, `.control_xs .segment` ->
  `var(--text-data, 12px)`; `.toggleChipDesc` -> `var(--text-meta, 12px)`; the four `var(--text-meta, 11px)`
  fallbacks -> `12px`; `.code` `0.85em` -> `max(0.85em, var(--text-data, 12px))` (could fall under 12 px inside small
  text). Heights kept; `.control_xs` and its segment padding-inline 8px -> 7px to absorb the wider glyphs.
- `frontend/src/ds/fontFloor.test.ts` (new) - the three roles are >= 12 px; no `font-size` px/rem literal or
  fallback < 12 px in `ds.module.css`, `base.css`, `tokens.css`; `--ds-fz-xs` >= 12 px.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - TypeScript: No errors found
- `npx eslint src/ds` - ESLint: No issues found
- `npx vitest --run src/ds` - Test Files 8 passed (8), Tests 36 passed (36)
- `npm run build` - built in 4m 8s, exit 0 (only the existing >500 kB chunk warning)
- `npx vitest --run src/domains` - Test Files 280 passed (280), Tests 1869 passed (1869); no domain failures
  from the token change.

Visual check `/dev/ui` (vite on :5391, in-app browser, stopped afterwards):
- 0 buttons, segments, chips, switches, tabs, tags, labels, fields or nav links where scrollWidth/scrollHeight is
  bigger than the client box (overflow probe over every such element).
- Text still under 12 px on the page: the DevUi page's own labels (`pages/Dev*`, exempt) and domain CSS only,
  all at 11 px: `shared/ui/DecisionFrame/DecisionFrame.module.css` `._actions kbd` (the `Esc` hint in Skip
  buttons), plus `_kind`/`_more`/`_tag` (DecisionFrame, `afttd`), `_label`/`_note`/`_hint`/`_or`/`_declineOr`/
  `_mapStatusCount` (`woqa9`), `_barTitle`/`_optionalCount` (`182g7`), `_cardName` (`16vv6`), `_tag`/`_subtitle`
  (`1kad9`), `_badge` (`1matc`), `_target` span (`44m9k`). None come from `src/ds` - they belong to T-0296..T-0298.
- Skipped / deviations: the in-app browser tab had a 1000x700 viewport and has no resize option, so the check ran at
  1000x700, not 1366x768. A narrower viewport is the harder case for overflow. Screenshots and a Playwright
  script file were refused (edit permission on paths outside the repo), so there is no image. Console showed only
  500s for missing `/static/*.jpg` art (expected without the backend/assets).

### Anti-vacuity

- `grep` in `frontend/src/{ds/**,styles/typography.css}` for `font-size` < 12px (`\d|1[01]` px or `0.[0-6]x rem`)
  plus the role definitions returns only the three role lines, all `0.75rem`. No font-size literal under 12 px
  is left in `src/ds`.
- `fontFloor.test.ts` failed (4/4) on its first run, when Vitest handed the CSS over as empty through `?raw`. That
  shows its assertions can fail. It reads the files with `node:fs` now and passes.

For the orchestrator:
- `frontend/src/styles/minFontSize.test.ts` still uses `MIN_PX = 11`. Raising it to 12 belongs to T-0299 (it
  would fail on the domain literals above until T-0296..T-0298 land).
