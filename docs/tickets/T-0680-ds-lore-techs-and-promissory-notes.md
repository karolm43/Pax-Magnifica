---
id: T-0680
title: Discordant Stars component lore, part 2 - all DS faction technologies and promissory notes
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

In the Faction Codex (PAX on), every Discordant Stars faction technology and promissory note opens with a lore line
like the official ones.

## Context

- Same decisions, model (**Muse Ember 1.1** `opencode-go/muse-ember-1.1#high` + `humanizer` skill), style and fact
  rules as `docs/tickets/T-0679-ds-lore-wiring-abilities-breakthroughs.md` `## Context` - read it first.
- Counts: technologies 68 (`assets/data/technologies/ds.json`), promissory notes 38
  (`assets/data/promissory_notes/ds.json`); ids as in `frontend/src/entities/data/dsCodex.ts`. Unit-upgrade
  technologies follow the official pattern in `cardLore.ts` `technology:319` (check how official unit-upgrade techs
  are keyed before writing).
- Files: `frontend/src/entities/lore/dsCardLore.ts` (created by T-0679), guard
  `frontend/src/entities/lore/dsCardLore.test.ts`.

## Steps

1. `frontend/src/entities/lore/dsCardLore.ts` - `technology` and `promissoryNote` entries for every DS id, faction by
   faction in `ds.json` order.
2. `frontend/src/entities/lore/dsCardLore.test.ts` - add `technology` and `promissoryNote` to the complete kinds.

## Done when

- Every DS faction tech and note shows lore in the Codex; guard green with the two kinds complete; anti-vacuity:
  blank one entry, the guard fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore
```

## Out of scope

- Other kinds, other lore files, DS action cards and relics, any code outside the two files.

## Result

Changed files:

- `frontend/src/entities/lore/dsCardLore.ts` - `technology` entries for all 68 DS faction technologies and
  `promissoryNote` entries for all 37 DS promissory notes referenced in `frontend/src/entities/data/dsCodex.ts`,
  faction by faction in `assets/data/technologies/ds.json` / `assets/data/promissory_notes/ds.json` order.
  Unit-upgrade technologies carry their own keyed entries, matching the official pattern in `cardLore.ts`
  (`ac2`, `cv2`, ...). Lore written with the `humanizer` skill loaded; facts only from each faction's
  `DS_FACTION_LORE` entry (Bentor redacted blocks excluded, none revealed) and the component name/text.
  Style per reviewer feedback on T-0679: 1-3 sentences, in-world, no rules phrasing, no numbers (digits or
  spelled-out counts - verified by a scan of both blocks), no game terms, varied openings and endings.
  `dspnblex` (Shared Misery, Blex) is unreferenced by any DS faction, absent from the mirror, and has no entry -
  same treatment as T-0679's skipped placeholders. The mirror carries 37 notes though the asset file has 38.
- `frontend/src/entities/lore/dsCardLore.test.ts` - `technology` and `promissoryNote` added to
  `COMPLETE_KINDS`, with `referencedDsIds` reading `faction.faction_tech` / `faction.promissory_notes` and
  `ALL_DS_IDS` keyed off the mirror's `technologies` / `promissoryNotes` maps. The existing assertions
  (referenced set equals mirror set, non-empty lore, lookup resolution, official ids never resolve to DS) now
  cover all four kinds.

QA (run in this session, `cd frontend`):

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0, no errors.
- `npx eslint src/entities/lore` - exit 0, no issues.
- `npx vitest --run src/entities/lore` - 6 test files, 32 passed (including `dsCardLore.test.ts` 3 passed).

Skipped checks: none of the ticket QA. The Codex page tests were not in this ticket's QA list (T-0679 ticket ran
them because it changed the lookup; this ticket changes only data + guard, and the lookup fallback already
covers both kinds).

### Anti-vacuity

Blanked the `technology:dsaxisb` entry in `dsCardLore.ts` to `""` and ran
`npx vitest --run src/entities/lore/dsCardLore.test.ts`: 2 failed, 1 passed - coverage assertion
(`technology:dsaxisb` lore empty) and lookup assertion
(`AssertionError: technology:dsaxisb: expected null to be ''`). Restored the entry and re-ran: 3 passed.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed in `frontend/src/entities/lore/dsCardLore.ts` only (the 37
`promissoryNote` + 68 `technology` entries rewritten with the `humanizer` skill reloaded; the committed
`ability`/`breakthrough` entries untouched):

- `dskyroy` no longer mentions "strategy cards" (now clan coin pinned to "the great offices listed on the
  council table on Poh"); the word `strategy cards` occurs 0 times in the new entries.
- De-templating pass: settings now come from each faction's `DS_FACTION_LORE` (Demis and the silent halls,
  Arche and Gghurn Theta, Drah roadstead, Aysis' Rest survivor camps, the Shimmering Veil and planetless
  stretches, Quarkyo's World, Prind foundries, Poh reliquaries, Rhune auroras, Discordia, Suros space,
  the cold iron, the swimvoids), not a generic harbour. Openings vary (names, places, times, actions,
  prepositional phrases) and the paired "X calls it / Y calls it" closer is gone entirely.
- Counts after the rewrite (scripted scan of the 105 new entries): `harbour` in 0 entries (was 79/105);
  entries opening with A/An/The: 0 (was 57/105); `calls it`: 0; `calls`: 0; `marker`: 0; `dice`: 0;
  spelled-out count words (one/two/.../half/once/twice): 0; sentences per entry: 2-3 throughout.

QA (run in this session, `cd frontend`):

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0, no errors.
- `npx eslint src/entities/lore` - exit 0, no issues.
- `npx vitest --run src/entities/lore` - 6 test files, 32 passed.


Orchestrator: attempt 2 reviewer APPROVE, QA green (vitest lore 32, tsc/eslint clean). NITs: 'Rohvhin Dhna' spelling, mild possessive openings.
