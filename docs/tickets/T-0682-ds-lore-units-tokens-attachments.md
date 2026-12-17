---
id: T-0682
title: Discordant Stars component lore, part 4 - DS units (flagships, mechs, faction units) and DS tokens and attachments
status: open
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
