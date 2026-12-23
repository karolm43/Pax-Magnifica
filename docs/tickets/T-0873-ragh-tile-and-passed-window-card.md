---
id: T-0873
title: Planet Ragh is drawn as a planet in a payment, a card whose window just passed plays from the Decisions panel
status: done
owner: builder
scope: frontend
created: 2026-12-23
---

## Goal

A player who pays with the planet Ragh sees the planet, not the promissory note Ragh's Call. A card offered in the Decisions
panel right after its window has passed (Blitz) is played by its button, instead of ending in an error.

## Context

Both defects are on `main`. The first was reported by the user on 2026-12-23; the backend is right in both cases.

**1. Ragh.** The planet and the promissory note share the id `ragh` (`assets/planets/ragh.json`,
`assets/data/promissory_notes/promissory_notes.json:20`).

- `describeOption` (`frontend/src/domains/offers/DecisionPickers.tsx:106`) tries every kind of `DESCRIBED_KINDS` on the bare
  `value` and accepts a hit when `label === value`. The label "Ragh" passes, although the option says it is a planet
  (`meta.planet`).
- `DecisionTile` (`frontend/src/domains/offers/DecisionTiles.tsx:248`) then draws the note.
- Only the look is wrong: the planet is what gets exhausted. The planet Emelpar shares its id with a relic (Scepter of Emelpar).
- Fix the cause: an option that says it is a planet is never described as another component. No list of ids.

**2. Card whose window just passed.** `GET` playability marks such a card `playable: true` with `hold_seq`
(`src/api/routers/action_cards.py:54-68`, `just_passed` in `src/core/hold_rewind.py:174`, RULES 53.7). The play request must
send that number back as `seq`.

- The hand does it: `BottomHandDock.tsx:534-538` and `:916`.
- The Decisions panel loses it: `HandPlay` in `frontend/src/domains/offers/HandReactionPrompts.tsx` has no such field, and
  `ActionCardPlayModal` in `frontend/src/domains/offers/AbilityPrompts.tsx:354` gets no `seq`, so the server answers 422.
- Copies of one card (Morale Boost 1-4) are merged into one row; the number must belong to the copy that is played.

## Steps

1. `frontend/src/domains/offers/DecisionPickers.tsx` - a planet option is not described as a card, note or relic.
2. `frontend/src/domains/offers/HandReactionPrompts.tsx`, `frontend/src/domains/offers/AbilityPrompts.tsx` - carry the number
   from the playability row to the play window. `BottomHandDock/reactionReady.ts` only if the row drops it.
3. Tests: `frontend/src/domains/offers/DecisionFields.test.tsx` or `PaymentTiles.test.tsx` (Ragh),
   `frontend/src/domains/game-shell/components/BottomHandDock/reactionPlayables.test.ts` (row) and a test that the play window
   opened from the Decisions panel receives `seq`.

## Done when

- A payment tile for Ragh and for Emelpar shows the planet: no note or relic text on it or in its tooltip.
- An option that really is the note Ragh's Call is still described as that note.
- Playing a card with `hold_seq` from the Decisions panel sends that `seq`; a card in an open window sends none.
- With several copies of one card, the `seq` sent is the one of the played card id.

### Anti-vacuity

Each new test must fail when its fix is reverted; list the reverts and the failures in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/offers src/domains/strategy src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- The Expedition button and window (T-0874).
- The order of required offers in the Decisions panel (note for the director in `QUEUE.md`).
- `BottomHandDock.tsx`, `DecisionColumn.tsx` and `reactionPlayables.ts`: changed by T-0867 in another worktree.
- Backend code and ids in `assets/`.

## Result

Changed files:

- `frontend/src/domains/offers/DecisionPickers.tsx` — `describeOption`: after the explicit
  `meta.ref` handling, an option marked `meta.planet` returns `null`, so it is never described
  as a card/note/relic sharing the planet's id. No id list; a real Ragh's Call option (no planet
  mark) is still described as the note.
- `frontend/src/domains/game-shell/components/BottomHandDock/reactionReady.ts` — `ReadyReaction`
  gains `seq`; an action row carries `row.hold_seq` when present (absent in an open window).
- `frontend/src/domains/offers/HandReactionPrompts.tsx` — `HandPlay` gains `seq`; the merged
  row's Play sends the kept copy's own `seq` (`r.seq` travels with the row's `id`).
- `frontend/src/domains/offers/AbilityPrompts.tsx` — the Decisions panel forwards `seq` to
  `ActionCardPlayModal` (the modal already played through the hold endpoints with it).
- Tests: `frontend/src/domains/offers/PaymentTiles.test.tsx` (Ragh + Emelpar planet tiles, note
  still described), `frontend/src/domains/game-shell/components/BottomHandDock/reactionPlayables.test.ts`
  (`readyReactions` row + merged-copies Play + open-window no-seq), `frontend/src/domains/offers/decisionVisible.test.tsx`
  (Decisions panel forwards `seq` to the play window; open window forwards none).

QA (run in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0, no output.
- `npx eslint src/domains/offers src/domains/game-shell/components/BottomHandDock` — exit 0.
- `npx vitest --run src/domains/offers src/domains/strategy src/domains/game-shell/components/BottomHandDock`
  — 51 test files passed, 324 tests passed.

Skipped: backend QA and Playwright/e2e (out of scope for this frontend ticket; another agent's
heavy QA is running in a second worktree). The uncommitted T-0837 work in the tree was not touched.

### Anti-vacuity

Each production hunk was reverted by editing only that hunk, the named test was re-run and failed,
then the hunk was restored and re-ran green (final full QA above):

- `DecisionPickers.tsx` guard removed → `PaymentTiles.test.tsx > a planet sharing its id with a note/relic is drawn as the planet; the note itself is still described (T-0873)` FAILED:
  `AssertionError: expected { …(2) } to be null` (the Ragh planet option was described as the promissory note). Restored → green.
- `reactionReady.ts` seq spread removed → two tests FAILED in `reactionPlayables.test.ts`:
  `readyReactions carry the hold-rewind seq (T-0873)` (`expected [ …(3) ] to deeply equal …`) and
  `playing a just-passed card from the Decisions panel sends its seq; copies keep the played copy's seq (T-0873)`
  (`expected "spy" to be called with arguments: [ { playerId: 'p1', …(4) } ]`). Restored → green.
- `HandReactionPrompts.tsx` `seq: r.seq` removed from `onPlay` → `… copies keep the played copy's seq (T-0873)` FAILED with the same spy assertion. Restored → green.
- `AbilityPrompts.tsx` `seq={playing.seq}` removed → `decisionVisible.test.tsx > a just-passed hand card opened from Decisions forwards its seq to the play window (T-0873)` FAILED
  (`Expected the element to have attribute: data-seq="77"`, got `none`). Restored → green.

Open questions: none.

### Attempt 2

Rework round 1 (ponytail review, no blockers from code review):

- `DecisionPickers.tsx`: deleted the dead `valueObject` branch (`if (!value) return null` above
  already returns for every non-string value, so `value.planet` could never be read there) and
  its `if`; only the `meta.planet` check remains. Comment shortened to the real rule. The same
  claim in the first `## Result` above is corrected. This is a pure refactor with unchanged
  behaviour — the Ragh/Emelpar tests pass unchanged.
- `reactionPlayables.test.ts`: the `readyReactions` case now also pins `hold_seq: 0` →
  `seq: 0`. Anti-vacuity for this new case: the spread was temporarily changed to a truthiness
  check (`row.hold_seq ? …`), the `readyReactions carry the hold-rewind seq (T-0873)` test FAILED
  (`zero1` lost its `seq: 0`), then the `!= null` check was restored → green.
- Plainly: the two "sends no seq" tests (`playing a card in an open window … sends no seq` in
  `reactionPlayables.test.ts` and `a hand card in an open window forwards no seq` in
  `decisionVisible.test.tsx`) are regression guards only. They do NOT fail on a revert of the
  seq plumbing — with no plumbing at all they still pass, because "no seq" is also the old
  behaviour. They pin the open-window half of the contract; the just-passed tests above are the
  ones that fail without the fix.

QA (attempt 2, in `frontend/` unless noted): `npx tsc --noEmit -p tsconfig.app.json` — exit 0;
`npx eslint src/domains/offers src/domains/game-shell/components/BottomHandDock` — exit 0;
`npx vitest --run src/domains/offers src/domains/strategy src/domains/game-shell/components/BottomHandDock`
— 51 test files passed, 324 tests passed; `uv run pytest -q tests/test_tickets.py` (repo root) —
6 passed.
