---
id: T-0299
title: Guard - a test fails when UI text under 12 px comes back
status: open
owner: builder
scope: frontend
created: 2026-12-09
---

## Goal

After T-0295..T-0298 no UI text is under 12 px. This ticket keeps it that way: a unit test reads the frontend
styles and fails on any new font size under 12 px that is not an explicitly marked exemption.

## Context

- User decision 2026-12-09: minimum 12 px for UI text everywhere. Exemptions (user-approved rule): text in the
  zoomable map world, `frontend/src/pages/Dev*`, text baked into an image - each kept literal carries
  `/* font-floor-exempt: <reason> */` (CSS) or `// font-floor-exempt: <reason>` (TSX) on the same line.
- Type roles: `frontend/src/styles/typography.css` (`--text-micro`, `--text-label`, `--text-meta` = 0.75rem after
  T-0295).
- Patterns that produced the old offenders: `font-size: <n>px`, `font-size: <n>rem|em`, `font: ... <n>px`, and
  inline `fontSize: <n>` / `fontSize: "<n>px"` in `.tsx`.
- Vitest can read files as text with Vite's `import.meta.glob("/src/**/*.css", { query: "?raw", import: "default",
  eager: true })` (check how other tests in `frontend/src` read raw files first and reuse that way if one exists).
- Existing guard style to follow: look for other repo-wide frontend guards with `graphify query "frontend guard
  test that scans source files"` before writing a new pattern.

## Steps

1. `+frontend/src/styles/fontFloor.test.ts` - scan every `.css` and non-test `.tsx`/`.ts` under `frontend/src`;
   fail with `file:line` on: a px size under 12; a rem size under 0.75; an em size under 0.75 (em is relative,
   so it must be a role variable instead); unless the line carries the exempt marker. Also assert the three small
   type roles in `typography.css` are at least 0.75rem.
2. Same file - one case proving the check bites: a fixed in-test sample (`font-size: 11px;` without marker) is
   reported, the same line with the marker is not.

## Done when

- The new guard (`+frontend/src/styles/fontFloor.test.ts`) is green on the tree after T-0295..T-0298.
- Removing the marker from one exempt line, or adding `font-size: 11px` anywhere, makes it fail with `file:line`
  (show both in `## Result`, then revert).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/styles
npx vitest --run src/styles
```

## Out of scope

- Changing any style file (if the guard finds a left-over offender, list it in `## Result` and stop - the director
  routes it to the owning ticket).
- Trailer files (`frontend/trailer/**`, `docs/trailer/**`).
