---
id: T-0661
title: Landing ground forces never gets stuck when the commit opens a choice (Viper EX-23, Research Team, reactions)
status: done
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

When I land ground forces and the landing opens a decision (the Firmament mech "coexist or not", Research Team,
an "after units are committed" reaction window), the landing stays done: the staged units are cleared, the
decision is answered, and then the invasion continues on its own (or I can land more units). Today, after
answering "Do not coexist", the panel keeps the already-landed units staged, the map pick and unit chip are dead,
and "Land N units" re-sends them and gets a 422 - the invasion cannot go on.

## Context

- Root cause (explore 2026-12-16): `frontend/src/domains/invasion/InvasionPanelBody.tsx:400-419` `landing()` does
  `await actions.commit(...)` then `await actions.next()`. The commit creates a mandatory offer flagged
  `HOLDS_INVASION` (`src/core/hooks/factions/firmament.py:1293-1296`), so the engine rejects `next`
  (`src/core/invasion.py:1004`, helper `:723-726`: "<label>: waiting for that choice first."). `post()`
  (`frontend/src/domains/invasion/useInvasion.ts:208-226`) throws, `run` (`InvasionPanelBody.tsx:269-279`) swallows
  it, and `setStage({})` (`:403`) never runs.
- Consequences: `armed` (`:370-373`, `remainingOf` in `invasionStage.ts:20-27`) becomes undefined, so
  `useMapPick` (`:385,393`) and the unit chip (`:672`) are disabled; `total` (`:397`) is stale and the Land button
  (`:682-698`) re-commits -> 422 (`src/core/invasion.py:369-373`); with empty cargo `InvasionPlanetCard.tsx:641-650`
  hides the steppers and Clear.
- Same shape for a reaction pause after commit (`UNITS_COMMITTED/AFTER`, `src/core/reaction_pause.py:172`,
  `invasion.py:333`).
- `flowWait` / `ownOffer` (`InvasionPanelBody.tsx:441-449`) already gate `useAutoContinue` (`:450-463`): the
  continue after the decision belongs there, not in `landing()`.
- Fluid flow (`docs/UI_DECISIONS.md` (g)): no extra "Continue" click; click budget `frontend/e2e/flowBudget.json`
  must not rise.
- Note: T-0665 moves the tactical invasion into a fullscreen scene but reuses this body's logic; this fix lands
  first and must survive the move.

## Steps

1. `frontend/src/domains/invasion/InvasionPanelBody.tsx` - clear the stage right after a successful commit,
   independent of `next`; call `next` only when no commit decision / reaction pause is open, otherwise let the
   existing auto-continue advance once the decision resolves. A stage that no longer matches the cargo is never
   re-sent.
2. `frontend/src/domains/invasion/InvasionPanelBody.test.tsx` - case: commit resolves, `next` rejects (offer
   pending) -> stage cleared, no second commit; after the offer resolves the invasion advances without a click.
   Case: after the decision, landing more units (cargo left) works.

## Done when

- Firmament scenario: land -> "Do not coexist" -> the invasion goes on to the next sub-step (or more units can be
  landed); no 422 in the feed or notices.
- Both new Vitest cases green; `### Anti-vacuity`: the first case fails on the old `landing()`.
- `frontend/e2e/flowBudget.json` unchanged.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/invasion
npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow
```

## Out of scope

- Backend (once-per-invasion decline is T-0660), layout/CSS, the fullscreen invasion scene (T-0665).

## Result

Changed files:
- `frontend/src/domains/invasion/InvasionPanelBody.tsx` - `landing()` clears the stage right
  after a successful `commit` (before any `next`); after the commit it reads the fresh game
  state from the query cache (`["playerData", gameId]`, refreshed and awaited by
  `actions.commit`) and calls `next` only when no commit decision / reaction pause is open
  (`landingBlocked`: pending offers of any player, reaction pause, held play, pending window,
  active combat). When a decision holds the invasion, the follow-up advance is deferred to
  `useAutoContinue` (`advanceOwed`, StrictMode-safe) once the decision resolves - only when no
  cargo is left (or "Land nothing" was clicked); with cargo left the panel stays at COMMIT
  with the cleared stage so more units can be landed. `flowWait` also treats any pending offer
  as a wait, and the failed auto-advance fallback covers `advanceOwed`. Results notice moved
  to `announceResults()` and runs on both the immediate and deferred advance.
- `frontend/src/domains/invasion/InvasionPanelBody.test.tsx` - two new StrictMode cases:
  commit opens a choice -> stage cleared, `next` not called while the choice is pending, no
  second commit; after the choice resolves the invasion advances once on its own. Second case:
  cargo left -> after the choice resolves the panel stays at COMMIT, map pick / chip enabled,
  landing more units commits only the new staging and advances. Mock `useQueryClient` exposes
  `getQueryData` returning the current mocked game state.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint src/domains/invasion` - no issues.
- `npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow` - 87 passed.
- `frontend/e2e/flowBudget.json` unchanged (no diff).

### Anti-vacuity

Temporarily restored the old `landing()` body (`commit` -> `next` -> `setStage({})`, with the
decision check removed) in `InvasionPanelBody.tsx` (edit tool only), then ran
`npx vitest --run src/domains/invasion/InvasionPanelBody.test.tsx` - 2 failed / 7 passed:
- "clears the stage when a commit opens a choice and advances once the choice resolves":
  `waitFor` at `InvasionPanelBody.test.tsx:345` timed out - the button stayed `Land 1 unit`
  (`Land nothing` not found) because `setStage({})` never ran after the rejected `next`.
- "lands more units after the choice resolves while cargo is left":
  `AssertionError: expected "spy" to not be called at all, but actually been called 1 times`
  at `InvasionPanelBody.test.tsx:397` (`actions.next` was called while the offer was pending).
Restored the new `landing()` hunk and re-ran: `InvasionPanelBody.test.tsx` 9/9 passed.

Skipped checks:
- `npm run e2e:flow` not run (ticket QA lists only tsc/eslint/vitest; backend flows untouched).
- Full backend QA not run (frontend-only scope).

Open questions: none.

### Attempt 2 (reviewer CHANGES_REQUESTED)

Addressed:
1. SHOULD_FIX - deferred advance is now derived from server state, not only local state:
   `serverAdvanceOwed` = `COMMIT` phase + attacker's seat + not a component invasion
   (`!view.source`) + forces already committed on a planet in the view (`view.planets[].committed`)
   + no cargo left; `owedAdvance = advanceOwed || serverAdvanceOwed` drives `useAutoContinue`
   (enabled, step key), the failed-auto fallback, and its retry (`landing`). A fresh mount /
   reload mid-decision with Custodians claimed and cargo exhausted now recovers once the
   pending decision resolves; local `advanceOwed` still covers the immediate in-session
   state and the explicit "Land nothing" click. No decision is auto-answered; `next` fires
   only when `flowWait` is clear (no pending offer of any player, no reaction pause / held
   play / pending window / combat).
2. NIT - test "keeps the stage when the commit itself is rejected and does not advance":
   commit rejects (422) -> stage kept ("Land 1 unit" still enabled), no `next`.
3. NIT - test "holds the landing advance while a reaction pause is open after the commit":
   `reactionPause` open after commit -> stage cleared, no `next`; after it closes exactly
   one `next`, no second commit.
4. New test "recovers a deferred commit advance on a fresh mount after a reload (StrictMode)":
   fresh render (not rerender) with the pending offer already present, COMMIT phase, units
   already committed, cargo empty and Custodians claimed ("Land nothing" disabled); no
   `next` while pending, then after the offer resolves exactly one `next` under StrictMode.

Changed files (Attempt 2 additions):
- `frontend/src/domains/invasion/InvasionPanelBody.tsx` - `committedOnServer`/`cargoLeft`/
  `serverAdvanceOwed`/`owedAdvance`, used in `useAutoContinue` and the failed-auto fallback.
- `frontend/src/domains/invasion/InvasionPanelBody.test.tsx` - 3 new tests (listed above);
  file total 12 tests.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint src/domains/invasion` - no issues.
- `npx vitest --run src/domains/invasion src/domains/game-shell/components/TacticalActionWindow` - 90 passed.
- `frontend/e2e/flowBudget.json` unchanged.

### Anti-vacuity (Attempt 2)

Temporarily changed `const owedAdvance = advanceOwed || serverAdvanceOwed;` to
`const owedAdvance = advanceOwed;` in `InvasionPanelBody.tsx` (edit tool only), then ran
`npx vitest --run src/domains/invasion/InvasionPanelBody.test.tsx` - 1 failed / 11 passed:
- "recovers a deferred commit advance on a fresh mount after a reload (StrictMode)":
  `waitFor` at `InvasionPanelBody.test.tsx:536` timed out - `actions.next` was never called
  after the offer resolved on the fresh mount.
Restored the line and re-ran: `InvasionPanelBody.test.tsx` 12/12 passed, full QA above 90 passed.
