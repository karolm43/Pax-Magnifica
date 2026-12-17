---
id: T-0681
title: Discordant Stars component lore, part 3 - all DS leaders (agents, commanders, heroes)
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

In the Faction Codex (PAX on), every Discordant Stars leader - agent, commander and hero, both Ghemina heroes -
opens with a lore line like the official leaders.

## Context

- Same decisions, model (**Muse Ember 1.1** `opencode-go/muse-ember-1.1#high` + `humanizer` skill), style and fact
  rules as `docs/tickets/T-0679-ds-lore-wiring-abilities-breakthroughs.md` `## Context` - read it first.
- Count: 103 leaders (`assets/data/leaders/ds.json`; name and title fields give who the leader is). Blue Reverie
  reworks `edynagent` (Allant - Elder Voice) and `gheminacommander` (Jarl Vel & Jarl Jotrun - Dual Raid Leaders):
  write lore for the reworked version as it appears in `frontend/src/entities/data/dsCodex.ts`.
- Official leader lore (`cardLore.ts` `leader:13`) speaks about the named person; keep that - a leader's lore must
  fit the person's name and title and their faction's `DS_FACTION_LORE`.
- Files: `frontend/src/entities/lore/dsCardLore.ts`, guard `frontend/src/entities/lore/dsCardLore.test.ts`.

## Steps

1. `frontend/src/entities/lore/dsCardLore.ts` - `leader` entries for every DS leader id, faction by faction.
2. `frontend/src/entities/lore/dsCardLore.test.ts` - add `leader` to the complete kinds.

## Done when

- Every DS leader shows lore in the Codex leaders strip and detail card; guard green; anti-vacuity: blank one entry,
  the guard fails.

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

- `frontend/src/entities/lore/dsCardLore.ts` - `leader` map only: lore for all 103 DS leaders
  referenced by `dsCodex.ts` factions, in faction order, including both Ghemina heroes and the
  Blue Reverie versions as they appear in `dsCodex.ts` (`edynagent` Allant - Elder Voice,
  `gheminacommander` Jarl Vel & Jarl Jotrun - Dual Raid Leaders). Each entry is about the named
  person (name and title) and set in that faction's worlds, institutions or people from
  `DS_FACTION_LORE`, with the `humanizer` skill loaded before writing. Bentor entries use only
  non-redacted material (storage halls, offices, councils); redacted blocks stay unrevealed.
  No other kind in this file was changed.
- `frontend/src/entities/lore/dsCardLore.test.ts` - added `leader` to `COMPLETE_KINDS`, with the
  referenced-id and all-id branches driven by `factions[].leaders` / `leaders` from `dsCodex.ts`.

Style scan over the 103 new entries (scripted, this session):

- Openings by first word: 101 distinct first words across 103 entries (only `Zelian` repeats,
  for the three Zelian leaders). Article-led openings (`The`/`A`/`An`): 0. Possessive-led
  openings (`His`/`Her`/`Their`): 0. The rest mix proper-name/title openings with place,
  object, material and clause openings.
- `harbour`: 0. `call`/`calls`/`called`/`calling`: 0. `record`/`ledger`/`file` (any form): 0.
- Digits: 9 digit characters, all inside proper-name designations spelled exactly as in
  `dsCodex.ts` (`Skhot Unit X-12`, `B-Unit 205643a`, `Roh'Vhin Dhna mk4`); no other digits.
- Spelled-out counts (`one`...`twelve`, ordinals, `single`, `pair`, `twin`, `both`, `half`): 0.
- Game terms (`agent`, `commander`, `hero`, `token`, `trade goods`, `exhaust`, `objective`,
  `agenda`, `strategy`, `card`, `player`): 0 within the leader entries.
- Every entry is two sentences of prose (abbreviations such as `C.O.O.` and `Spc.` aside);
  no em/en dashes.

QA (run in `frontend/` this session):

- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint src/entities/lore` - no issues.
- `npx vitest --run src/entities/lore` - 6 files, 32 tests passed (including the extended
  `dsCardLore.test.ts` with `leader` complete).

Skipped checks: none of the ticket QA. Nothing committed.

### Anti-vacuity

Blanked the `axishero` entry in `dsCardLore.ts`, then ran
`npx vitest --run src/entities/lore/dsCardLore.test.ts`: 2 failed, 1 passed -
`leader:axishero: expected '' not to be ''` (coverage, line 65) and
`leader:axishero: expected null to be ''` (lookup, line 73). Restored the entry and re-ran:
3 passed.

### Attempt 2

Reviewer SHOULD_FIX addressed: rephrased the four flagged entries without count words, keeping
meaning, facts and style - `dihmohnhero` (served as Admiral before younger exiles took the
watch), `freesystemshero` (colonies across the sector answered; `once`/`dozens` removed),
`kyrocommander` (Hierophant Kah read forbidden ritual beside the Kyro in Poh's temple),
`zelianagent` (guilty hands that did the cutting, burning, and listening). Only those entries
were touched.

Re-scanned the whole 103-entry leader map for count words - `once`, `twice`, `dozen(s)`,
`hundred(s)`, `thousand(s)`, `score(s)`, plus `one`...`twelve`, ordinals (`first`...`tenth`),
`single`, `pair`/`paired`, `twin`, `both`, `half`, `few`, `several`: **0 found**.

QA (attempt 2, `frontend/`): `npx eslint src/entities/lore` - no issues;
`npx vitest --run src/entities/lore` - 6 files, 32 tests passed. Status back to `review`.


Orchestrator: attempt 1 reviewer CHANGES_REQUESTED (count words), attempt 2 checked by the orchestrator on the 4 rewritten entries; QA green (vitest lore 32, eslint clean).
