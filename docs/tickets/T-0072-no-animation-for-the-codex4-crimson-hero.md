---
id: T-0072
title: The Codex 4 preview of the Crimson hero has no animation entry until Liberation of Ordian exists
status: done
owner: builder
scope: frontend
created: 2026-12-05
---

## Goal

The animation tables and `/dev/fx` list only heroes that can appear in the main game. "A Tall Stranger"
(`redcreusshero`, Codex 4) belongs to the Liberation of Ordian scenario and is left out until that mode is added.

## Context

- User decision 2026-12-05: exclude `redcreusshero` until the whole Liberation of Ordian mode is added.
- The engine already never uses it: `src/core/hooks/factions/crimson.py:494-497` declares `redcreussagent`,
  `redcreusscommander`, `redcreusshero` superseded by the Thunder's Edge leaders (the Crimson faction data names the TE
  ones). Data stays in `assets/data/leaders/pok.json:74-111`; Codex 4 stays enabled (guard).
- Dead frontend entries: `KeyMoments/heroBoardFx.ts:1007` (`redcreusshero: { ...FRAGMENT_REALITY }`),
  `pages/DevFxPage.catalog.ts:246`, `KeyMoments/heroBoardFx.test.ts:172` (list of engine heroes),
  `KeyMoments/crimsonFx.test.ts:68`. `frontend/src/entities/data/leaders.ts:346-372` is card data: leave it.

## Steps

1. Remove the `redcreusshero` recipe key and its `/dev/fx` entry; keep `FRAGMENT_REALITY` for `crimsonhero`.
2. Tests: drop it from the engine-hero list; if the test derives the list from data, derive it from heroes that are
   not superseded instead of hardcoding. Add one line in `heroBoardFx.ts` near `crimsonhero`: the Codex 4 preview is
   left out until Liberation of Ordian (T-0072).

## Done when

- `grep redcreusshero frontend/src` finds only `entities/data/leaders.ts` and the comment; tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/game-shell/components/KeyMoments
npx vitest --run src/pages src/domains/game-shell/components/KeyMoments
```

## Out of scope

- Backend, `assets/`, `assets/enabled_sources.json`, other Codex 4 content, the Liberation of Ordian mode itself.

## Result

Changed files:

- `frontend/src/domains/game-shell/components/KeyMoments/heroBoardFx.ts` — dropped
  `redcreusshero: { ...FRAGMENT_REALITY }`; the comment above `crimsonhero` now records that the
  Codex 4 preview is left out until Liberation of Ordian (T-0072). `FRAGMENT_REALITY` stays for `crimsonhero`.
- `frontend/src/pages/DevFxPage.catalog.ts` — removed the `redcreusshero` `HERO_PLACE` entry (the
  `/dev/fx` hero list itself is derived from `HERO_BOARD_FX`).
- `frontend/src/domains/game-shell/components/KeyMoments/heroBoardFx.test.ts` — dropped `redcreusshero`
  from the hardcoded engine-hero list. The list is not derived from data, so it was edited in place.
- `frontend/src/domains/game-shell/components/KeyMoments/crimsonFx.test.ts` — dropped the
  `id !== "redcreusshero"` exclusion from the "other marks" filter.

`grep redcreusshero frontend/src` now hits only `entities/data/leaders.ts:372` and the T-0072 comment in
`heroBoardFx.ts:1005`. `entities/data/leaders.ts` untouched.

QA (all exit 0, run in this session):

- `npx tsc --noEmit -p tsconfig.app.json` — 0
- `npx eslint src/pages src/domains/game-shell/components/KeyMoments` — 0, no issues
- `npx vitest --run src/pages src/domains/game-shell/components/KeyMoments` — 0, 221 passed / 0 failed

Skipped: none of the ticket's commands. No backend checks (frontend-only, out of scope).

Open questions: none. The working tree still carries ~150 unrelated uncommitted files from other
builders; only the four files above were touched. Not committed.
