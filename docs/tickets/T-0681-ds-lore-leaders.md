---
id: T-0681
title: Discordant Stars component lore, part 3 - all DS leaders (agents, commanders, heroes)
status: open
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
