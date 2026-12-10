---
id: T-0299
title: Guard - a test fails when UI text under 12 px comes back
status: open
owner: builder
scope: frontend
created: 2026-12-09
---

## Goal

After T-0295..T-0298 no UI text is under 12 px. This ticket keeps it that way: the existing repo-wide font guard
is raised from 11 to 12 px and widened, so it fails on any new font size under 12 px that is not an explicitly
marked exemption. A bare `<small>` can no longer fall back to the browser's ~10 px default.

## Context

- User decision 2026-12-09: minimum 12 px for UI text everywhere. Exemptions (user-approved rule): text in the
  zoomable map world, `frontend/src/pages/Dev*`, text baked into an image - each kept literal carries
  `/* font-floor-exempt: <reason> */` (CSS) or `// font-floor-exempt: <reason>` (TSX) on the same line.
- **Two font guards already exist - extend, do not add a third:**
  - `frontend/src/styles/minFontSize.test.ts` - repo-wide CSS scan, but `MIN_PX = 11` (`:5`) and it only matches
    `font-size: <n>px` (`:23`). This is the file to extend.
  - `frontend/src/ds/fontFloor.test.ts` (T-0295) - design-system literals and fallbacks only. Leave it as is.
- Type roles: `frontend/src/styles/typography.css` (`--text-micro`, `--text-label`, `--text-meta` = 0.75rem after
  T-0295, `--text-data` = 12 px).
- Patterns that produced the old offenders: `font-size: <n>px`, `font-size: <n>rem|em`, `font: ... <n>px`,
  `var(--text-x, <n>px)` fallbacks, `clamp(<n>px, ...)` floors, `font-size: smaller|x-small|xx-small`, and
  inline `fontSize: <n>` / `fontSize: "<n>px"` in `.tsx`.
- Floored shape that must pass: `font-size: max(var(--text-data), 0.8333em);` (T-0296 used it in 20 `... small`
  rules, T-0297 reuses it).
- Bare `<small>` without a CSS rule renders at the UA default `font-size: smaller` (10-10.8 px). T-0296 found it in
  "Waiting for reactions...", the tactical "1/2" and `ExtraDicePicker`; each was patched locally. A single base
  rule closes it for good.

## Steps

1. `frontend/src/styles/minFontSize.test.ts` - raise the floor to 12 px and scan every `.css` and every non-test
   `.ts`/`.tsx` under `frontend/src`. Fail with `file:line` on: a px size under 12 (also inside `font:` shorthand,
   `var(--text-*, <n>px)` fallbacks and the first argument of a `clamp(` used as a font size); a rem size under
   0.75; a bare em size under 0.75; `font-size: smaller|x-small|xx-small`; inline `fontSize` under 12. A line with
   the exempt marker is skipped; `max(var(--text-...), <x>em)` counts as floored. Assert the three small type
   roles in `typography.css` are at least 0.75rem.
2. Same file - one case proving the check bites: fixed in-test samples (`font-size: 11px;`,
   `font-size: smaller;`, `var(--text-micro, 10px)`) are reported; the same lines with the marker are not;
   `max(var(--text-data), 0.8333em)` is not.
3. `frontend/src/styles/typography.css` - add one base rule `small { font-size: max(var(--text-data), 0.8333em); }`
   and assert it exists in the guard (keeps future bare `<small>` at 12 px or more).

## Done when

- `minFontSize.test.ts` enforces 12 px with the wider patterns and is green on the tree after T-0295..T-0298.
- Removing the marker from one exempt line, or adding `font-size: 11px` anywhere, makes it fail with `file:line`
  (show both in `## Result`, then revert).
- The base `small` rule is in `typography.css`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/styles
npx vitest --run src/styles src/ds
npm run build
```

## Out of scope

- Changing any other style file (if the guard finds a left-over offender, list it in `## Result` and stop - the
  director routes it to the owning ticket).
- `frontend/src/ds/fontFloor.test.ts`.
- Trailer files (`frontend/trailer/**`, `docs/trailer/**`).
