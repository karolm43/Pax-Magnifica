---
id: T-0502
title: Left panel says "decide on pending offers" only when you have one; collapsed plate shows the full name
status: done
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

## Result

- `frontend/src/domains/offers/OffersModal.tsx` - the `mine` filter behind `useDecisionOffers` extracted as the
  exported selector `decisionOffersForPlayer(offers, forPlayer, shownElsewhere)`; the hook now calls it
  (behaviour unchanged, its existing tests still green). No other change in that file.
- `frontend/src/domains/game-shell/components/GameStatePanel.tsx`:
  - `WindowSection` (now exported for tests, takes `playerData` from `PlateBody`) resolves the viewer's seat the
    same way `AbilityPrompts` does (`useNetworkMe`, network seat or `null` locally) and asks `useDecisionOffers`
    - no second filter. The REACTION line is "Decide on the pending offers in the offers window." only when that
    returns an offer for the viewer; otherwise it is "Waiting for <current responder>." (name via the existing
    `playerNameForColor`, falling back to the responder id). Other window types and the God-Mode close vent are
    unchanged.
  - Collapsed plate (PT-10): `headerMeta` replaced by the exported `plateHeaderText` - open keeps the full label
    + `R<n>` meta; collapsed shortens the label first ("Action phase" -> "Action · R2") and puts the active
    player's full name in the meta with `metaTitle`. `PlateHeader` (exported) renders the meta with that `title`.
- `frontend/src/domains/game-shell/components/GameStatePanel.module.css` - `.headerMeta` gains `flex: 1 1 auto`
  (min-width 0 and the ellipsis rule already existed), so the name takes the remaining width and is the only
  header text that ellipsises.
- `+frontend/src/domains/game-shell/components/GameStatePanel.test.tsx` (4 tests):
  REACTION + only another player's offer -> no offers line, "Waiting for The Vuil'Raith.";
  REACTION + own offer -> offers line shown, no waiting line;
  collapsed plate -> label "Action · R2", full name present with `title="The Vuil'Raith"`;
  open plate -> full label + "R2" meta unchanged.
  The reaction tests run the real `useDecisionOffers`/`decisionOffersForPlayer` selector (only
  `useGameState`/`useOffers`/`useNetworkMe`/`useBoardEditor` are mocked).

### Anti-vacuity

Temporarily reverted step 1 only (`reactionLine` forced back to the unconditional `elsewhere` text, edited back
afterwards - no git commands used):

- `npx vitest --run src/domains/game-shell/components/GameStatePanel.test.tsx` FAILED as expected:
  `GameStatePanel reaction line (T-0502) > no own offers -> no 'Decide on the pending offers', names who we wait for`
  - `AssertionError: expected <span class="_label_39318b"></span> to be null` at
    `expect(screen.queryByText(/Decide on the pending offers/)).toBeNull()` (received the offers line), 1 failed / 3 passed.
- Change restored; the same file green again (see QA).

### QA (inside `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0 ("TypeScript: No errors found"). (One mid-session run briefly
  showed a single error in the parallel T-0487 builder's `CardRevealBanner.tsx`; green on re-run, file not touched here.)
- `npx eslint src/domains/game-shell/components src/domains/offers` - exit 0, no findings.
- `npx vitest --run src/domains/game-shell/components src/domains/offers` - 112 test files, 678 tests, all passed.
  (First folder run showed 1 failure in the parallel T-0487 builder's
  `describeActivity.publicActions.test.tsx`; green on re-run after they finished - not touched here.)
- No backend QA (ticket is frontend-only).

### Open questions

- None. Note: the waiting line names the window's current responder (from `pendingWindow`) rather than rendering
  `waitText` - in a REACTION window the generic wait-reason text is neutralised to "Reaction window: …" for
  non-deciders (T-0334), which would not say who we wait for; the responder name satisfies the Goal wording.

## Out of scope

- `DecisionColumn.tsx` / `AbilityPrompts.module.css` (T-0496); backend window/offer creation.
