---
id: T-0680
title: Discordant Stars component lore, part 2 - all DS faction technologies and promissory notes
status: open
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
