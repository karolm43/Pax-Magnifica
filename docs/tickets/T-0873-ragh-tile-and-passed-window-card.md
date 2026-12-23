---
id: T-0873
title: Planet Ragh is drawn as a planet in a payment, a card whose window just passed plays from the Decisions panel
status: open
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
