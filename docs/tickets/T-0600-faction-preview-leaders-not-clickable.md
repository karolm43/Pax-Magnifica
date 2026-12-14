---
id: T-0600
title: Faction preview - leader (agent / commander / hero) chips cannot be clicked
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

In the faction preview window (lobby and Codex page) every leader chip opens its card detail on click, as the
abilities, technologies, units and promissory note chips do.

## Context

- User report 2026-12-14: "agents cannot be clicked in the faction preview".
- The preview was reordered and restyled by T-0540 (committed `376bb58c`): `frontend/src/domains/setup/preview/
  FactionPreview.tsx` (leaders section), `FactionPreview.module.css`, shared `frontend/src/domains/setup/
  FactionBackdrop.{tsx,module.css}` (portrait layer, quote, feather mask). Possible causes to check, do not assume:
  an overlay / pseudo-element or the scrolling column's "More below" cue covering the leaders, `pointer-events`, the
  leaders rendered as plain text (no button / no ref) after the reorder, or a z-index stacking issue.

## Steps

1. Reproduce with a test: render the preview (scene and page variants), click a leader chip by role, expect the
   leader detail (same popover / card component used elsewhere) to open. Confirm whether it is a regression from
   T-0540 (`git show 376bb58c^:...` comparison) and name the cause in the Result.
2. Fix with the smallest change; reuse the existing leader card / popover component.

## Done when

- Leader chips open their detail in both variants (lobby preview, Codex page); test fails before and passes after.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup/preview src/pages/public/codex src/domains/setup/FactionBackdrop.tsx
npx vitest --run src/domains/setup/preview src/pages/public/codex
```

## Out of scope

- Preview layout and look (T-0540), lore texts.

## Result

Cause (named): the leaders strip entries were rendered as a plain `<figure>`
with no button, no `SmoothPopover` target and no click handler at all — there
was nothing to click. Not an overlay / pseudo-element / `pointer-events` /
z-index problem, and **not a T-0540 regression**: `git show
376bb58c^:frontend/src/domains/setup/preview/FactionPreview.tsx` shows
`LeaderArt` byte-identical before `376bb58c`, and the T-0540 diff does not
touch it. The bug dates from the strip's introduction (T-0525): the preview
runs `FactionSummary` with `hideLeaders`, suppressing its clickable
`LeaderChip`s, and the replacement big-art strip never got the popover.

Fix (smallest change, reusing existing components): `LeaderArt` is now a
`<button>` (same `leaderFigure` styling, plus button resets in the module CSS)
wrapped in `SmoothPopover`, opening the shared `LeaderDetailsCard` — the same
card `LeaderChip` shows in game. Covers both variants, since lobby preview and
Codex page both render this strip (`page` and `scene` layouts).

Changed files:

- `frontend/src/domains/setup/preview/FactionPreview.tsx` — `LeaderArt`
  becomes a button + `SmoothPopover` + `LeaderDetailsCard`.
- `frontend/src/domains/setup/preview/FactionPreview.module.css` — button
  resets on `.leaderFigure` (look unchanged).
- `frontend/src/domains/setup/preview/FactionPreview.test.tsx` — new click
  test for both layouts; the leaders-once assertion now expects the strip
  button instead of no button.
- `frontend/src/pages/public/codex/FactionCodexPage.test.tsx` — two
  assertions used "no button with that name" as the no-duplicate proxy; they
  now assert exactly one button (the strip entry), preserving the intent.

### Anti-vacuity

- Before the fix: new test failed at
  `FactionPreview.test.tsx:256` — `getByRole("button", { name: /Carth of Golden Sands/ })`
  found no such element (no button existed).
- With the production change temporarily disabled
  (`opened={false}` on the popover, edited back afterwards): both layout tests
  failed at line 260 — `findByText("Tripartite Governor")` never appeared.
- Restored: `npx vitest --run src/domains/setup/preview/FactionPreview.test.tsx -t "opens the leader detail"`
  → 2 passed.

### QA

- `npx vitest --run src/domains/setup/preview src/pages/public/codex` →
  33 passed, 1 failed. The failure is the known hacan-lore issue in the
  parallel session, not this change (noted, not fixed):
  `FactionPreview.test.tsx:166` `findByText(/trade embargoes as punishment/)`.
- `npx eslint src/domains/setup/preview src/pages/public/codex src/domains/setup/FactionBackdrop.tsx`
  → clean (exit 0).
- `npx tsc --noEmit -p tsconfig.app.json` → 2 errors, both in the parallel
  builder's out-of-scope files (`src/domains/setup/creator/LobbyCreator.test.tsx:61`,
  `miltyAccept.test.tsx:18`); no errors in preview/codex/backdrop files.

Open questions: none.
