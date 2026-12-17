---
id: T-0679
title: Discordant Stars component lore, part 1 - the DS lore file and its lookup, plus lore for all DS abilities and breakthroughs
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

In the Faction Codex (PAX on), every Discordant Stars ability and breakthrough opens with a lore line exactly like an
official one. This ticket also creates the DS lore file and the lookup the next three DS lore tickets fill.

## Context

- User decisions 2026-12-17: every DS faction component gets lore "like official" (abilities, faction techs,
  breakthroughs, leaders, promissory notes, units, DS tokens/attachments); DS action cards and relics NOT now.
  Missing lore is written by **Muse Ember 1.1** (`opencode-go/muse-ember-1.1#high`) with the `humanizer` skill
  loaded before writing - the orchestrator dispatches the builder on that model.
- Audit 2026-12-17: DS components have 0 lore anywhere (no `cardLore` entry, no asset `flavorText`).
  Counts: abilities 103 (`assets/data/abilities/ds.json`), breakthroughs 34 (`breakthroughs/ds_breakthroughs.json`).
  The Codex reads them from `frontend/src/entities/data/dsCodex.ts` (T-0676), including the Blue Reverie
  reworks (`radiance`, `desperados`, `plausible_deniability`, `stealth_insertion`) - write lore for the reworked
  version. Skip entries that are only data placeholders (e.g. the "Outdated Ability - please remove" entry in
  `abilities/ds.json:154`) if no DS faction references them; list skipped ids in `## Result`.
- Lore system: `frontend/src/entities/lore/cardLore.ts` (format `"id": "text", // Name`, kinds `ability:453`,
  `breakthrough:418`, `technology:319`, `leader:13`, `promissoryNote:178`, `unit:588`, `attachment:530`,
  `feature:555`), lookup `frontend/src/entities/lore/lookupLore.ts:45-88` (`lookupCardLore`, `unitLoreId`
  `:64-69`). `cardLore.ts` is official + generator-templated (`scripts/gen_lore_template.py`,
  `tests/test_gen_lore_template.py`) - keep DS out of it.
- Style and facts: match the neighbouring official entries of the same kind (1-3 sentences, in-world voice, no
  rules text, no numbers, no game terms). Facts come only from that faction's `DS_FACTION_LORE` entry
  (`frontend/src/entities/lore/dsFactionLore.ts`) and the component's name/text in the asset; never invent canon
  that contradicts them. Vary openings across one faction (T-0555 flagged DS repetition). Bentor lore has
  redacted blocks - do not reveal them.
- Source-leak guard: `tests/test_card_source_guard.py` / `src/audit/card_sources.py:94` allowlists lore files - add
  the new file with a reason if the guard flags it.

## Steps

1. `+frontend/src/entities/lore/dsCardLore.ts` - `DS_CARD_LORE` with the same kind keys as `cardLore.ts`, same line
   format, header comment (display only, PAX Codex, written with Muse Ember + humanizer, sources rule above).
2. `frontend/src/entities/lore/lookupLore.ts` - `lookupCardLore` falls back to `DS_CARD_LORE` after the official
   and PAX maps miss (official ids always win); unit upgrades keep inheriting the base unit's lore.
3. `frontend/src/entities/lore/dsCardLore.ts` - lore for all 103 abilities (minus skipped placeholders) and all 34
   breakthroughs, faction by faction in `ds.json` order.
4. `+frontend/src/entities/lore/dsCardLore.test.ts` - coverage guard driven by `dsCodex.ts`: a list of COMPLETE kinds
   (now `ability`, `breakthrough`) whose every DS id must have non-empty lore; later tickets add their kind to the
   list. Plus: an official id never resolves to DS lore.

## Done when

- A DS ability or breakthrough in the Codex shows lore; `dsCardLore.test.ts` green with `ability` and
  `breakthrough` complete; anti-vacuity: blank one entry, the guard fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lore
npx vitest --run src/entities/lore src/pages/public/codex
cd .. && uv run pytest -q tests/test_card_source_guard.py tests/test_gen_lore_template.py
```

## Out of scope

- `cardLore.ts`, `paxLore.ts`, `dsFactionLore.ts` texts; other DS kinds (T-0680..T-0682); DS action cards and relics;
  any layout change.

## Result

Changed files:

- `frontend/src/entities/lore/dsCardLore.ts` (new) - `DS_CARD_LORE` with all 17 kinds (empty maps for the
  kinds later tickets fill); lore for all 91 DS abilities referenced in `dsCodex.ts` and all 34 DS
  breakthroughs, faction by faction. Lore written with the `humanizer` skill loaded; facts only from
  each faction's `DS_FACTION_LORE` entry (Bentor redacted blocks excluded) and the component
  name/text in `dsCodex.ts`, including the Blue Reverie reworks (`radiance`, `desperados`,
  `plausible_deniability`, `stealth_insertion` written for the reworked versions).
- `frontend/src/entities/lore/lookupLore.ts` - `lookupCardLore` falls back to `DS_CARD_LORE` after the
  official and PAX maps miss (base id, then alias target); official ids always win. `unitLoreId`
  treats a DS unit slot as "own" lore, so unit upgrades keep inheriting the base unit's lore.
- `frontend/src/entities/lore/dsCardLore.test.ts` (new) - coverage guard driven by `dsCodex.ts`:
  `COMPLETE_KINDS = ["ability", "breakthrough"]`, every referenced DS id must have non-empty lore
  and resolve through `lookupCardLore`; plus an official id never resolves to DS lore.
- `src/audit/card_sources.py` - allowlist entry for `contagion` in `dsCardLore.ts` (the guard flagged
  the DS ability id, same as the existing `dsCodex.ts` entry).

Skipped ids (in `assets/data/abilities/ds.json` but unreferenced by any DS faction, hence absent
from the mirror and without lore): `enlightenment`, `royal_decree`, `for_glory`, `heroic_tales`,
`military_engineers`, `fervor`, `policy_the_economy_empower`, `policy_the_economy_exploit`,
`policy_the_environment_plunder`, `policy_the_environment_preserve`, `policy_the_people_connect`,
`policy_the_people_control`.

QA (run in this session):

- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint src/entities/lore` - no issues.
- `npx vitest --run src/entities/lore src/pages/public/codex` - 7 test files, 47 passed.
- `uv run pytest -q tests/test_card_source_guard.py` - passed (after the allowlist entry above;
  it first flagged `dsCardLore.ts:119 contagion`).
- `uv run pytest -q tests/test_gen_lore_template.py` - FAILED, unrelated to this ticket:
  `test_generated_files_are_in_sync` renders the PAX audit from `docs/PAX_COVERAGE.md`, which a
  parallel session has uncommitted edits in (counts 248/275 on disk vs 245/272 rendered). This
  ticket touches neither `paxLore.ts` nor the audit output. Listed as skipped for the orchestrator.

### Anti-vacuity

Blanked the `oracle_ai` entry in `dsCardLore.ts` and ran
`npx vitest --run src/entities/lore/dsCardLore.test.ts`: 2 failed, 1 passed - coverage assertion
(`ability:oracle_ai` lore empty) and lookup assertion
(`AssertionError: ability:oracle_ai: expected null to be ''`). Restored the entry and re-ran:
3 passed.


Orchestrator: reviewer APPROVE, QA green (vitest lore+codex 47, tsc/eslint clean, card_source_guard 6). test_gen_lore_template red only from the parallel session's uncommitted docs/PAX_COVERAGE.md (T-0653), not this ticket. NITs: no absolute count pin, DS unit branch of unitLoreId untested until T-0682.
