---
id: T-0762
title: Replay highlight scrolls into the visible map band, not under the Activity rail
status: done
owner: builder
scope: frontend
created: 2026-12-19
---

## Goal

When a replay step highlights a system, the map scrolls it to the centre of the part of the map the player can
see (left of the Activity rail), not to the centre of the full width where the rail covers it.

## Context

- Backlog 2026-12-18 (T-0720 review).
- `frontend/src/hooks/useScrollToReplayHighlight.ts:36-42` centres on `viewport.left + viewport.width / 2`.
- T-0720 helper: `mapBand(areaWidth, activityWidth)` and `activityRailWidth()` in
  `frontend/src/state/activityRail.ts:15-34`; reference use in `scrollMapHitIntoBand`,
  `frontend/src/domains/search/searchHits.ts:63-93` (and `PannableMapView.tsx:195`). Keep the T-0703
  `clientToLayoutPx` conversion.

## Steps

1. `frontend/src/hooks/useScrollToReplayHighlight.ts` - compute the horizontal centre from `mapBand(...)`
   (same way as `searchHits.ts:78`); vertical stays as is.
2. The hook's test (`rg -l useScrollToReplayHighlight frontend/src`; create `+frontend/src/hooks/useScrollToReplayHighlight.test.ts`
   if none) - with a mocked Activity rail width, the scroll target is the band centre; with no rail, unchanged.

## Done when

- Test passes; reverting step 1 makes it fail (anti-vacuity).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/hooks
npx vitest --run src/hooks src/state
```

## Out of scope

- Search hits, map panning, the Activity rail itself.

## Result

### Changed files

- `frontend/src/hooks/useScrollToReplayHighlight.ts` â€” horizontal scroll now targets the centre of
  `mapBand(clientToLayoutPx(viewport.width), activityRailWidth())` (layout px, same formula as
  `searchHits.ts:78`); vertical scroll unchanged.
- `frontend/src/hooks/useScrollToReplayHighlight.test.ts` (new) â€” mocked Activity rail in the DOM:
  scroll-left equals band centre with rail open, full viewport centre with no rail; vertical unchanged.

### QA

- `npx tsc --noEmit -p tsconfig.app.json` â€” TypeScript: No errors found.
- `npx eslint src/hooks` â€” ESLint: No issues found.
- `npx vitest --run src/hooks src/state` â€” PASS (86) FAIL (0).
- `uv run pytest -q tests/test_tickets.py` â€” 6 passed.

### Anti-vacuity

Temporarily reverted step 1 (restored `viewport.left + viewport.width / 2` centring, with
`void mapBand; void activityRailWidth;`) and ran
`npx vitest --run src/hooks/useScrollToReplayHighlight.test.ts`:
`centres the highlight in the map band left of the Activity rail` failed at line 81
(`expect(options.left).toBeCloseTo(1850 - 760, 5)` â†’ expected 900 to be close to 1090);
the no-rail test stayed green as expected. Restored the change and re-ran the test: 2 passed.

### Open questions

None. No e2e run (another lane).

### Attempt 2

Ponytail rework:

- Must fix 1: `useScrollToReplayHighlight.ts` now computes `band` before the visibility guard and
  checks `target.right <= viewport.left + layoutToClientPx(band.width) - VIEWPORT_MARGIN`
  (`layoutToClientPx` from `@/utils/layoutViewport`), so a highlight under the Activity rail scrolls
  into the band. New test: "scrolls a highlight lying under the Activity rail into the map band"
  (target x=1600â€“1700, 380px rail â†’ `left` 890).
- Should fix 2: `setup()` takes `scale`, sets `--ui-scale` and scales mock rects in client px like
  `fitBoard.test.ts`; the rail case runs at scales 0.85, 1.25 and 1.
- Nice 3: `left` is clamped with `Math.max(0, ...)` like `searchHits.ts:91`, covered by the
  "clamps the scroll target to the start of the map" test.

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` â€” TSC OK.
- `npx eslint src/hooks` â€” ESLint: No issues found.
- `npx vitest --run src/hooks` â€” 8 files / 41 tests passed (hook test: 6 passed).

Anti-vacuity (Attempt 2): temporarily reverted the guard change (restored
`target.right <= viewport.right - VIEWPORT_MARGIN` with `void layoutToClientPx`) and ran
`npx vitest --run src/hooks/useScrollToReplayHighlight.test.ts`:
`scrolls a highlight lying under the Activity rail into the map band` failed at line 126
(`expect(scrollTo).toHaveBeenCalledTimes(1)` â†’ expected spy to be called 1 times, got 0); other 5
tests stayed green. Restored the guard and re-ran: 6 passed.
