---
id: T-0762
title: Replay highlight scrolls into the visible map band, not under the Activity rail
status: open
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
