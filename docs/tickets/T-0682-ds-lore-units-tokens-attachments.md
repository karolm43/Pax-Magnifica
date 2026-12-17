---
id: T-0682
title: Discordant Stars component lore, part 4 - DS units (flagships, mechs, faction units) and DS tokens and attachments
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

In the Faction Codex (PAX on), every Discordant Stars flagship, mech and faction unit, and every DS faction
component chip (tokens and attachments), opens with a lore line like the official ones. After this ticket every DS
faction component has lore.

## Context

- Same decisions, model (**Muse Ember 1.1** `opencode-go/muse-ember-1.1#high` + `humanizer` skill), style and fact
  rules as `docs/tickets/T-0679-ds-lore-wiring-abilities-breakthroughs.md` `## Context` - read it first.
- Units: 112 entries in `assets/data/units/ds.json`; upgraded units inherit the base unit's lore through
  `unitLoreId` (`frontend/src/entities/lore/lookupLore.ts:64-69`) exactly as official upgrades do - write lore only
  for the ids that need their own slot (check the official `unit:588` map for the pattern) and list inherited ids in
  `## Result`. Blue Reverie rework: the Tnelis mech is now "Daedalon" (`tnelis_mech` in `dsCodex.ts`).
- Tokens/attachments: the DS entries `factionComponents.ts` got in T-0677 (from `tokens/ds.json` and
  `attachments/ds.json`), keyed `feature` / `attachment`; the chip popover already renders lore after T-0678.
- Files: `frontend/src/entities/lore/dsCardLore.ts`, guard `frontend/src/entities/lore/dsCardLore.test.ts`.

## Steps

1. `frontend/src/entities/lore/dsCardLore.ts` - `unit`, `feature` and `attachment` entries for every DS id that needs
   one.
2. `frontend/src/entities/lore/dsCardLore.test.ts` - add `unit` (with upgrade inheritance), `feature`, `attachment`
   to the complete kinds, and one final check: every component id a DS faction references in `dsCodex.ts` (plus its
   faction-component chips) resolves to non-empty lore.

## Done when

- Every DS faction component in the Codex shows lore; guard green with all kinds complete; anti-vacuity: blank one
  unit entry, the guard fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore src/pages/public/codex
```

## Out of scope

- Other lore files, DS action cards and relics, any code outside the two files.

## Result

Changed files:

- `frontend/src/entities/lore/dsCardLore.ts` - `unit` lore for all 93 DS unit ids that own a slot
  (every `units` entry in `dsCodex.ts` without `upgradesFromUnitId`), `feature` lore for the 4 DS chip
  keys (`glory`, `wound`, `gledge_core`, `sigil`), `attachment` lore for all 17 DS chip keys
  (`encryptionkey`, `gledgebase`, `lizhotrap`..`lizhotrap6`, the 4 Veldyr branch offices, `automatons`,
  `garden_worlds`, `olradin_mech_res`, `olradin_mech_inf`). Written with the `humanizer` skill and the
  T-0684 style guide; facts only from each faction's `DS_FACTION_LORE` block and the component's own
  name/text (Bentor redacted blocks untouched; the Tnelis mech is "Daedalon"). The existing `ability`
  entries named `glory` and `garden_worlds` are untouched; the new `feature`/`attachment` entries are
  separate texts under their own kinds.
- `frontend/src/entities/lore/dsCardLore.test.ts` - `unit`, `feature` and `attachment` added to
  `COMPLETE_KINDS`; the DS unit-upgrade inheritance test (no own slot for upgrades, `unitLoreId`
  resolves to the base, concrete Trade Port II case); and one final coverage check that every id a DS
  faction references in `dsCodex.ts` (abilities, techs, leaders, promissory notes, breakthrough, units
  via `unitLoreId`, generic craft via official lore) plus every `source: "ds"` faction-component chip
  (`factionComponents.ts`) resolves to non-empty lore, with the feature/attachment lore keys asserted
  to be exactly the T-0678 chip keys.

Inherited unit ids (19 upgrades, no own slot, lore read from the base through `unitLoreId`):
`celdauri_spacedock2`, `cheiran_dreadnought2`, `cymiae_infantry2`, `dihmohn_dreadnought2`,
`florzen_fighter2`, `ghemina_carrier2`, `gledge_pds2`, `khrask_cruiser2`, `kjalengard_carrier2`,
`lizho_fighter2`, `mirveda_pds2`, `mykomentori_spacedock2`, `nivyn_mech2`, `nokar_destroyer2`,
`rohdhna_warsun2`, `tnelis_destroyer2`, `vaylerian_cruiser2`, `veldyr_dreadnought2`, `zelian_infantry2`.

Own-slot units no faction lists (still given lore): `tribune3`, `mirveda_fighter3`, `celdauri_celagrom`,
`olradin_mech_negative`, `olradin_mech_positive`, `rohdhna_warsun3`. Mirror tokens with no chip
(`glory2`, `glory3`, `blight`, `freesystems_raccoon`, `freepeople`) stay chip-less, as in T-0677.

Style measurement (script-measured over the maps; official = `cardLore.ts` unit+feature+attachment):

| | n | words avg (range) | 1 sentence | 2 sentences | 3+ | direct speech | document | short (<=18w) |
|---|---|---|---|---|---|---|---|---|
| Official | 144 | 24.8 (9-48) | 102 (71%) | 37 (26%) | 5 (3%) | 10 (7%) | 2-3 (~2%) | 10 (7%) |
| DS new | 114 | 23.9 (11-37) | 78 (68%) | 33 (29%) | 3 (3%) | 10 (9%) | 3 (3%) | 18 (16%) |

Per kind, DS new: unit 93 (avg 23.9 words, 64 one-sentence, 9 speech, 3 documents - Cymiae signal,
Curator transmission, Roh'Dhna works order), feature 4 (26.5 avg, 0 speech like official), attachment
17 (23.4 avg, 1 speech). Speech punctuation copies `cardLore.ts` (`"Quote," Name said, ...`); named
speakers are only that faction's `DS_FACTION_LORE` quote author (the Weaver, Demi-Queen Mdcksssk,
Grand Admiral Krosh Ypru IV, Ygegnad, Issac of Sinci, Speygh, Kal Vrinn, Pahn Silverfur) or an unnamed
role (a raid herald, the Li-Zho plotter).

Style scan of the 114 new entries (zero unless noted): digits 0 (roman numerals only inside copied
proper names such as Trade Port I, Nightingale V); count words 0 (one/two/.../first/second/once/twice/
single/both/pair/dozen/alone/half/twin); game terms 0 (token, attachment, unit, mech, flagship, combat,
hit, ability, fighter, dreadnought, cruiser, carrier, destroyer, spacedock, capacity, fleet supply);
"harbour" 0; "calls it" 0; semicolons 0; em/en dashes 0; article-led openings 0; possessive-led
openings 0; first person outside quotes 0 (the scan's `I` hits are roman "I" inside copied unit names).

QA (run in this session, `cd frontend`):

- `npx vitest --run src/entities/lore/dsCardLore.test.ts` - 5 passed.
- `npx tsc --noEmit -p tsconfig.app.json` - exit 0, no errors.
- `npx eslint src/entities/lore` - exit 0, no issues.
- `npx vitest --run src/entities/lore src/pages/public/codex src/domains/setup` - 34 files, 356 passed.

### Anti-vacuity

Blanked the `augers_flagship` unit entry in `dsCardLore.ts` and ran
`npx vitest --run src/entities/lore/dsCardLore.test.ts`: 3 failed, 2 passed -
`AssertionError: unit:augers_flagship: expected '' not to be ''` (coverage),
`AssertionError: unit:augers_flagship: expected null to be ''` (lookup), and
`augers:unit:augers_flagship: expected null not to be null` (final coverage). Restored the entry and
re-ran: 5 passed.


Orchestrator: reviewer coverage/facts/guards OK, QA green (vitest 356, tsc/eslint clean). Reviewer SHOULD_FIX (92% short coda closers vs 22% official) carried into T-0684 step 4, which rewrites DS lore style across all kinds; NIT: two A-led openings miscounted in the scan.
