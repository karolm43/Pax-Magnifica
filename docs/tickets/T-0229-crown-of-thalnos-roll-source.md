---
id: T-0229
title: The Crown of Thalnos roll fires from the relic, not from a random ship
status: done
owner: builder
scope: frontend
created: 2026-12-08
---

## Goal

When the PAX relic The Crown of Thalnos adds its dice in a space combat, the battle window shows them as the
relic's roll: a labelled roll entry with its own source, not bolts fired by an arbitrary ship of that side. This
ticket is the logic and a plain working look; the sprite/animation is a later `designer` ticket.

## Context

- Engine: `src/core/battle.py:70` (`_CROWN_ENTRY = "crownDice"`), `:1420-1425` (roll entry appended to the owner's
  rolls). Dice stage counts it: `frontend/src/domains/battle/DiceTray.tsx:66,73`.
- Bug: `frontend/src/domains/battle/manoeuvres.ts:344-346` — no ship element matches `crownDice`, so
  `pool = own` and a random ship fires the bolts.
- Register: `docs/ANIMATIONS_PLAN.md:2305-2309` (Crown of Thalnos: NONE), `docs/tickets/QUEUE.md:131-132`.
- Tone and rules for battle visuals: `docs/ANIMATIONS.md`. No new animation here.

## Steps

1. `frontend/src/domains/battle/manoeuvres.ts` (and the roll-entry mapping it uses) — a non-ship roll entry such
   as `crownDice` gets its own source: no ship bolts; the dice and the roll label name "The Crown of Thalnos".
   Generic for any non-unit roll entry, no `if name ==` on the card.
2. Vitest: a volley with a `crownDice` entry fires no ship bolt and shows the relic label.

## Done when

- In a space combat with the Crown of Thalnos, no ship fires for the relic's dice; the roll is labelled.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle
```

## Out of scope

- `src/**`, the relic's sprite or animation (designer follow-up), other relics.

## Result

The relic's dice are no longer fired by an arbitrary ship. One generic rule: a roll entry whose
`baseType` matches no unit on its side is not a ship's roll. Its dice stay in `rolls` (the dice table
and the roll table, labelled by the engine's `name` - "The Crown of Thalnos"), but it makes no bolt
and no hull fires it. No `if name == "crownDice"` anywhere.

Changed files:

- `frontend/src/domains/battle/manoeuvres.ts` - `planVolley` keeps only bolts whose `baseType` has a
  unit on that side (the `pool = own` fallback is gone, so `type` is always non-empty); non-unit
  entries (crown dice, granted-AFB `relic` dice) plan no shot and no flight.
- `frontend/src/domains/battle/BattleVolley.tsx` - the no-director (reduced motion) fallback also
  drops a bolt whose type has no hull in the field instead of borrowing a random ship.
- `frontend/src/domains/battle/useBattleFx.ts` - the roll-entry -> bolt mapping (`boltsFor`) takes
  the unit types of the firing side and skips non-unit entries, so no worthless crown bolt exists.
  BOMBARDMENT is exempt on purpose: its lances come from orbit and `ProximaVolley` needs one bolt
  per die.
- `frontend/src/domains/battle/crownOfThalnos.test.tsx` - new: 4 tests (planner, no-plan render,
  volley mapping, roll-table label).

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - clean. (First run failed on
  `src/domains/player/.../LeaderWing.tsx` from another builder's in-flight `RulesText` type change;
  that file was fixed by its owner during this ticket and the rerun is clean.)
- `npx eslint src/domains/battle` - clean.
- `npx vitest --run src/domains/battle` - 416 passed, 0 failed.

Skipped: backend QA (`src/**` untouched), full frontend suite (out of scope; the battle folder is
the change's surface), `npm run build` (no imports/assets/Vite change).

### Anti-vacuity

Stashed the three production files, ran the new file on the old code:
`3 failed | 1 passed`.
- `plans no shot for a non-unit roll entry...` -> `expected [ 'ship', 'crown', 'relic' ] to deeply
  equal [ 'ship' ]` (line 103).
- `draws no beam for a crownDice bolt...` -> `expected 2 to have a length of 1` (line 109).
- `keeps the relic dice and its label...` -> `expected true to be false` on
  `bolts.some(b => b.baseType === "crownDice")` (line 119).
- The 4th test (`names the relic roll in the battle window's roll table`) stayed green on purpose:
  the label already came from the engine's roll entry; it guards that the fix keeps the dice and the
  name instead of filtering them out.

Restored the files, reran: `4 passed`. Full folder after restore: `416 passed`.

Open questions: none.

