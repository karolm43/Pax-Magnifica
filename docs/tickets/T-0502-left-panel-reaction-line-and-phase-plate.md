---
id: T-0502
title: Left panel says "decide on pending offers" only when you have one; collapsed plate shows the full name
status: open
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

The game state panel on the left tells the viewer "Decide on the pending offers in the offers window" only when
that viewer really has an offer to decide; otherwise it says who the game is waiting for. When the panel is
collapsed to its one-line plate, the active faction's name is shown in full when there is room (PT-10).

## Context

- Open question in `docs/audit/playtest_2026-12-13/REPORT.md` (official-6p seqs 474 and 647: text shown, no offers
  window) and PT-10 (`official-6p/000182.png`, "ACTION PHASE · R2 · The Vu...").
- Text: `frontend/src/domains/game-shell/components/GameStatePanel.tsx:736-743` `WINDOW_RESOLVED_ELSEWHERE`
  (`REACTION: "Decide on the pending offers in the offers window."`), rendered `:795`, `:817`, `:824-826` whenever
  `gameState.pendingWindow` is a REACTION with a current responder - it never checks `pendingOffers` or the
  viewer's seat.
- Offers the viewer can act on: `frontend/src/domains/offers/OffersModal.tsx:271-283` (`useDecisionOffers` ->
  `mine`), used by `AbilityPrompts.tsx:134`. Reuse that selector (export it if needed); no second filter.
- Waiting wording: reuse the existing wait-reason text (`TurnStatusChip` / `waitReasons` in game-shell) for
  "Waiting for <player>".
- PT-10: `GameStatePanel.tsx:296-297` (`phaseLabel` + `headerMeta`), `:1338-1350` `headerMeta(...)` adds the
  player name when collapsed; CSS `GameStatePanel.module.css:11-17` (`.panel` width 300 px, overflow hidden),
  `:66-71` `.headerMeta` (min-width 0, no ellipsis). Give the name the remaining width with its own ellipsis and a
  `title` with the full name; shorten the phase label first if needed ("Action · R2").
- No `GameStatePanel` test exists.

## Steps

1. `frontend/src/domains/game-shell/components/GameStatePanel.tsx` - REACTION line only when the viewer has at
   least one offer of their own; otherwise the waiting line.
2. `GameStatePanel.tsx` / `GameStatePanel.module.css` - collapsed header: name keeps its width, ellipsis only on
   the name, full name in `title`.
3. `+frontend/src/domains/game-shell/components/GameStatePanel.test.tsx` - REACTION window + no own offers -> no
   "Decide on the pending offers"; with an own offer -> shown; collapsed plate exposes the full faction name.

## Done when

- The offers line never shows without an offer for the viewer; the plate shows names in full when they fit.
- Tests of step 3 green; `### Anti-vacuity`: the "no own offers" test fails with step 1 reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components src/domains/offers
npx vitest --run src/domains/game-shell/components src/domains/offers
```

## Out of scope

- `DecisionColumn.tsx` / `AbilityPrompts.module.css` (T-0496); backend window/offer creation.
