---
id: T-0679
title: Discordant Stars component lore, part 1 - the DS lore file and its lookup, plus lore for all DS abilities and breakthroughs
status: open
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
