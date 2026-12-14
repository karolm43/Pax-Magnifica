---
id: T-0514
title: Spectators never see decision offers; "Not now" remembers per game; battle offers not shown twice
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

A spectator or a seatless host watching a game sees the "you have offers" line and ability prompts meant for players,
because an empty seat id is treated as "show everything". A "Not now" click on a reaction prompt is remembered for the
whole browser session, so it also hides the same card in the next game. Battle offers can appear both in the battle
window and in the decision column. After this ticket a viewer without a seat sees no offers, a dismissal belongs to one
game, and every offer shows in exactly one place.

## Context

- `frontend/src/domains/offers/OffersModal.tsx:263` `decisionOffersForPlayer(offers, forPlayer, shownElsewhere)` - falsy
  `forPlayer` means "all"; same pattern at `frontend/src/domains/offers/AbilityPrompts.tsx:130` (T-0502 nits,
  `docs/tickets/QUEUE.md` T-0502 row). Consumers: `GameStatePanel.tsx` (T-0502), `DecisionColumn`, `AbilityPrompts`.
- "Not now": `frontend/src/domains/offers/HandReactionPrompts.tsx:90,110` `useDismissedReactionKeys` /
  `dismissReactionKey` - module-level store, not keyed by game (T-0423 nit); component dismissals in `AbilityPrompts`
  are local state (lost on remount).
- Spectator flag: central `useIsSpectator` (T-0475).
- `shownElsewhere` has no battle entry (T-0502 nit): offers rendered by `frontend/src/domains/battle/**` must be excluded
  from the column while the battle window is open.
- Tests query by role (`AGENTS.md`); T-0502 tests used text - convert the ones you touch.

## Steps

1. `frontend/src/domains/offers/OffersModal.tsx` - empty / missing seat returns no offers; callers that want "all"
   (God-Mode / dev pages) pass an explicit flag.
2. `frontend/src/domains/offers/AbilityPrompts.tsx` - same rule; component dismissals use the same per-game store as
   reactions.
3. `frontend/src/domains/offers/HandReactionPrompts.tsx` (+ the store file it imports) - dismissals keyed by game id
   (and cleared when the game changes).
4. `shownElsewhere` - add battle offers while the battle overlay is open.
5. Tests: `+frontend/src/domains/offers/decisionOffersForPlayer.test.ts`, extend `AbilityPrompts.test.ts`,
   `GameStatePanel.test.tsx` (spectator: no offers line, by role).

## Done when

- Spectator / seatless host: no offers line, no ability prompts (test).
- A dismissal in game A does not hide the prompt in game B (test).
- A battle offer is listed once (test).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers src/domains/game-shell/components
npx vitest --run src/domains/offers src/domains/game-shell/components
```

## Out of scope

- `AbilityPrompts.module.css`, `DecisionColumn.tsx` layout (T-0496); backend offers.

## Result

Changed files:

- `frontend/src/domains/offers/OffersModal.tsx` - `decisionOffersForPlayer` / `useDecisionOffers` take an
  explicit `DecisionOfferScope { showAll }`; an empty/missing seat returns no offers, `showAll` is the
  only way back to "every offer" (local/solo, God-Mode/dev). Battle exclusion (`shownElsewhere`) kept.
- `frontend/src/domains/offers/AbilityPrompts.tsx` - local play passes `showAll` explicitly; a seatless
  network viewer gets neither offers nor available-now rows (`visibleAvailableNow` gains `showAll`,
  falsy seat = nothing). Battle-handled offer ids from `useBattleDecisionSlot.handled` are passed as
  `shownElsewhere` (renamed `inBattle` -> `battleHandled` for clarity; the wiring already existed).
  Component "Not now" dismissals moved from local state to the shared per-game store (same pruning:
  an entry lives only while its row is available).
- `frontend/src/domains/offers/HandReactionPrompts.tsx` - reads/writes/prunes dismissals with its
  `gameId`.
- `frontend/src/domains/game-shell/components/BottomHandDock/reactionPlayables.ts` (the dismissal
  store) - buckets keyed by `${gameId}\0${playerId}`; activating a new game clears the other games'
  buckets; legacy signatures gain an optional trailing `gameId` and callers that pass none (the hand
  dock banner read, untouched) fall back to the active game bucket. Generic
  `dismissPromptKey`/`pruneDismissedPromptKeys`/`useDismissedPromptKeys`/`dismissedPromptKeysFor`
  added for the component frames, plus `useDismissalStoreVersion` for multi-owner reads.
- `frontend/src/domains/game-shell/components/GameStatePanel.tsx` (immediate caller neighbour) -
  passes `{ showAll: !me?.network }` to the one selector; the reaction line span gained `role="status"`
  so tests query it by role.
- Tests: `+frontend/src/domains/offers/decisionOffersForPlayer.test.ts` (seat filtering, seatless =
  none, explicit `showAll`, battle offer excluded/listed once),
  `frontend/src/domains/offers/AbilityPrompts.test.ts` (seatless = no rows, local `showAll`, per-game
  component + hand-card dismissals, game switch clears),
  `frontend/src/domains/game-shell/components/GameStatePanel.test.tsx` (spectator and seatless host:
  no offers line, queried by role; T-0502 reaction-line tests converted to role queries).

QA (in `frontend/`, run this session):

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0, no errors.
- `npx eslint src/domains/offers src/domains/game-shell/components` - exit 0, no issues.
- `npx vitest --run src/domains/offers src/domains/game-shell/components` - 116 files, 708 tests passed.
- Skipped: backend QA (frontend-only ticket), e2e (not in the ticket QA list).

### Anti-vacuity

- Seatless fix: temporarily reverted `decisionOffersForPlayer` to the old falsy-seat-means-all filter
  (edit tool, own file only), ran `decisionOffersForPlayer.test.ts` + `GameStatePanel.test.tsx`:
  3 failed - "an empty/missing seat (spectator, seatless host) sees no offers", "a spectator sees no
  offers line, by role", "a seatless host sees no offers line, by role". Restored; both files green
  (part of the 25-test targeted run and the full QA run above).
- Per-game dismissals: temporarily reverted the store's `bucketKey` to ignore the game id, ran
  `AbilityPrompts.test.ts`: 3 failed - "a component dismissal in game A does not hide the prompt in
  game B", "a hand-card dismissal in game A does not hide the same card in game B", "changing the game
  clears the previous game's dismissals". Restored; green again.
- Battle-once: the exclusion itself already existed (`battleDecisionSlot.handled` ->
  `shownElsewhere`, pinned by the pre-existing `useDecisionOffers.test.tsx`); the new pure-selector
  test pins it again. No behaviour change to revert there.

Open questions: none. Note for the orchestrator: other agents' uncommitted work sits in the same tree
(battle folder, rules docs, KeyMoments); `BottomHandDock.tsx` itself was not touched - its legacy
store call keeps working via the active-game fallback, and it can pass its existing `gameId`
explicitly in a follow-up if wanted.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes:

1. Namespace-aware pruning (`reactionPlayables.ts`): dismissal buckets are now sub-buckets per
   namespace (`hand` = `actions:`/`notes:` keys, `component` = `<player>:<kind>:<component>` keys,
   inferred by `dismissalNamespaceOf`). `pruneDismissedPromptKeys` takes an optional namespace and
   prunes only that sub-bucket; `pruneDismissedReactionKeys` always prunes `"hand"`, and
   `AbilityPrompts` prunes `"component"`, so neither owner can delete the other's "Not now" entries.
   New test "the two prune owners do not delete each other's dismissals" runs both prune owners on
   one bucket and asserts both dismissals survive (and each owner still prunes its own namespace).
   Anti-vacuity: the test was added BEFORE the fix and failed on the attempt-1 code with
   `expected [ 'actions:Sabotage' ] to include 'p1:leader:berekar'` (the hand prune deleted the
   component dismissal); green after the fix.
2. Loading gate: `showAll` is now `me !== undefined && !me.network` in both `AbilityPrompts.tsx` and
   `GameStatePanel.tsx` (conservative while `/network/me` loads, like `useIsHost`). New
   GameStatePanel test "while /network/me is still loading, no foreign offers are shown" (me =
   undefined, offers for p1+p2 pending, queried by role). Anti-vacuity: temporarily reverting the
   GameStatePanel gate to `!me?.network` made exactly that test fail (1 failed, 6 passed); restored.
3. NIT: dead `pruneDismissed` removed from `AbilityPrompts.tsx` and its two tests dropped.
4. NIT: `BottomHandDock.tsx:351` now passes its existing `gameId` to `useDismissedReactionKeys`
   (one line; no other BottomHandDock file touched).

QA (frontend/, this session): `npx tsc --noEmit -p tsconfig.app.json` exit 0;
`npx eslint src/domains/offers src/domains/game-shell/components` exit 0;
`npx vitest --run src/domains/offers src/domains/game-shell/components` - 116 files, 708 tests passed
(the two new tests replace the two removed `pruneDismissed` tests). Status stays `review`.
