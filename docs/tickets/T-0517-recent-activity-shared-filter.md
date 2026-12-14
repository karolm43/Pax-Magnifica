---
id: T-0517
title: "What just happened" reuses the Activity panel filter; banner styles stop leaking; toggle tested
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

The short "What just happened" list in decision windows and reaction banners copies its filter and markup from the
Activity panel, so the two can disagree about which events a player sees. A style rule in the held-play banner also
restyles that list. This ticket makes the list reuse the Activity panel's own filter and line component, scopes the
banner style, and adds the missing toggle test.

## Context

- T-0424 nits (`docs/tickets/QUEUE.md` T-0424 row): "`HeldPlayBanner.module.css:42-46` `.text span` overrides
  RecentActivity styles; `hideRecentActivity` prop unused; filter/markup duplicated from ActivityPanel; no HeldPlayBanner
  toggle test".
- Files: `frontend/src/domains/game-shell/components/ActivityPanel/RecentActivity.tsx` (+ test), ActivityPanel filter
  (`rg -n "filter" frontend/src/domains/game-shell/components/ActivityPanel/*.tsx`),
  `frontend/src/shared/ui/DecisionFrame/DecisionFrame.tsx:108,146,289` (`hideRecentActivity` - used only by its test:
  either a real caller needs it or remove it), `BottomHandDock/HeldPlayBanner.tsx`, `HeldPlayBanner.module.css`
  (designer T-0494 owns this CSS file - wait for it).

## Steps

1. Extract the Activity panel's visibility filter into one exported function; `RecentActivity` uses it and the same line
   component as the panel.
2. `HeldPlayBanner.module.css` - scope `.text span` so it no longer matches RecentActivity.
3. `DecisionFrame.tsx` - remove `hideRecentActivity` (and its test case) unless a caller needs it.
4. `+frontend/src/domains/game-shell/components/BottomHandDock/HeldPlayBanner.test.tsx` - the "What just happened" toggle
   expands and collapses (by role).

## Done when

- One filter for both lists (test: an event hidden in the panel is hidden in the list); toggle test passes.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/BottomHandDock src/shared/ui/DecisionFrame
npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/BottomHandDock src/shared/ui/DecisionFrame
```

## Out of scope

- Which events Activity shows (backend), banner layout.
