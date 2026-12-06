---
id: T-0131
title: Remove the five faction animations the user dropped
status: done
owner: builder
scope: frontend
created: 2026-12-06
---

## Goal

Five faction moments stop playing any animation: Bastion's The Icon, Crimson's Sundered, Crimson's agent
Ahk Ravin (the ship swap), Obsidian's Neural Parasite, and the Obsidian plot Seethe. The cards keep working
exactly as before; only the board / battle effect, its stage caption and its `/dev/fx` entry disappear.

## Context

- User decisions 2026-12-05 in `docs/ANIMATIONS_PLAN.md`: § "`drop`" (The Icon, Sundered) and the faction
  lines marked `Decision: drop` (Ahk Ravin under Crimson, Neural Parasite (Obsidian) and Seethe under
  Firmament and Obsidian). Visionaria Select is already removed (T-0054) — nothing to do.
- Precedent: T-0054 and T-0065 removed `subatomic`, `nanomachines`, `deepwroughtbt`, `galvanize`,
  `miniaturize` the same way; follow how those were removed (read their `## Result`).
- Where they live today (grep `bastionbt|icon_rally|sundered|mirrorswap|parasite|seethe` in `frontend/src`):
  - `domains/game-shell/components/KeyMoments/heroBoardFx.ts` (`FxMark` union + recipes `mirrorswap`,
    `sundered`, `seethe`, the Icon recipe), `signatureFx.ts` (`technologies:parasite-obs`),
    `KeyMomentStage.tsx` (captions `mirrorswap`, `sundered`, `seethe`), `keyMoments.ts` (fact → moment
    mapping for these fx), `shared/ui/SignatureMarks/SignatureMarks.tsx` (`Parasite`, `GLYPHS.parasite`),
    `domains/map/components/layers/HeroFxMarks.tsx` (`DRAW` entries), `pages/DevFxPage.catalog.ts`.
  - Tests: `crimsonFx.test.ts`, `firmamentFx.test.ts`, and any test asserting these keys.
- Engine side stays: the facts (`sundered`, `crimson_swap`, `obsidian_fx`, `icon_rally`, the
  `ability_used` notes) are still written by `src/core` and still reach the Activity feed. Do not touch
  `src/`. The Blade's Orchestra (`orchestra`) shares the `obsidian` moment kind and must keep playing.
- Docs: the rows of these five in `docs/rules/R64.md` §64.4/64.5 are removed or marked removed (as T-0065 did),
  and the five lines in `docs/ANIMATIONS_PLAN.md` get `Now: ❌ REMOVED (T-0131)`.

## Steps

1. Remove the five recipes, their `FxMark` / glyph names, drawings, CSS used only by them, captions, fact
   mapping that only feeds them, and the `/dev/fx` catalog entries.
2. Keep every other moment of the same kinds working (Crimson breaches and Sever, Obsidian Orchestra).
3. Update / delete the tests that asserted the removed recipes; add one test per removed key that the fact
   no longer produces a stage moment / signature (like T-0065 did), and one that Orchestra still does.
4. `docs/rules/R64.md` rows and `docs/ANIMATIONS_PLAN.md` marks as in Context.

## Done when

- No recipe, glyph or caption for the five keys remains (`grep` over `frontend/src` finds only the engine fact
  types in `boardQueries.ts` / `keyMoments.ts` if they are still needed for the feed).
- The Activity feed still describes all five events (no change in `describeActivity.tsx`).
- QA below green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers src/pages
npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/pages src/styles
```

## Out of scope

- Anything in `src/` (backend), `describeActivity.tsx`, other factions' animations, new drawings.

## Result

Status: `review`. The five faction animations are removed end to end; their cards/feeds keep
working. Removed recipes, `FxMark` names, drawings, CSS-only data, captions, fact mappings and
`/dev/fx` entries for The Icon, Sundered, Ahk Ravin (mirrorswap), Neural Parasite (Obsidian) and
Seethe. Crimson breaches/Sever and Obsidian Orchestra remain.

### Changed files
- `frontend/src/domains/game-shell/components/KeyMoments/heroBoardFx.ts` — removed `ICON_BOARD_FX`,
  `CRIMSON_BOARD_FX.mirrorswap/sundered`, `OBSIDIAN_BOARD_FX.seethe`, FxMark names `icon`,
  `mirrorswap`, `sundered`, `seethe`, `parasite`.
- `frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts` — `ObsidianFx`/`CrimsonFx`
  trimmed; `bastionMoments` returns `[]`; crimson/obsidian moment handlers no longer emit the
  removed fx.
- `frontend/src/domains/game-shell/components/KeyMoments/signatureFx.ts` — removed
  `technologies:parasite-obs`.
- `frontend/src/domains/game-shell/components/KeyMoments/KeyMomentStage.tsx` — removed captions,
  baseRecipe/playFx branches and Icon caption render.
- `frontend/src/shared/ui/SignatureMarks/SignatureMarks.tsx` — removed `Parasite` glyph.
- `frontend/src/domains/map/components/layers/HeroFxMarks.tsx` — removed marks from Exclude lists.
- `frontend/src/domains/map/components/layers/HeroBoardFxLayer.tsx` — removed imports/branches/defs
  for `IconMark`, `MirrorSwapMark`, `SunderedMark`, `SeetheMark`.
- `frontend/src/domains/map/components/layers/BastionFxMarks.tsx`, `CrimsonFxMarks.tsx`,
  `FirmamentFxMarks.tsx` — removed the drawings and their constants.
- `frontend/src/pages/DevFxPage.catalog.ts` — removed `/dev/fx` entries.
- Tests updated: `bastionFx.test.ts`, `crimsonFx.test.ts`, `firmamentFx.test.ts`,
  `BastionFxMarks.test.tsx`, `CrimsonFxMarks.test.tsx`, `FirmamentFxMarks.test.tsx`,
  `signatureMarks.test.tsx`, `keyMoments.test.ts`.
- Docs: `docs/rules/R64.md`, `docs/ANIMATIONS_PLAN.md`.

### QA
```
cd frontend
npx tsc --noEmit -p tsconfig.app.json
  TypeScript: No errors found (exit 0)
npx eslint src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers src/pages
  No issues found (exit 0)
npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/pages src/styles
  1 failing test file unrelated to this ticket: src/domains/map/components/hooks/useUnitDrag.test.tsx
  (9 failures) — caused by another worker's uncommitted changes to shared/ui/Unit* (useGameContext).
  Excluding that file: 109 test files / 632 tests passed, exit 0.
  Targeted run of touched areas: 87 files / 517 tests passed, exit 0.
```
Backend: `uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py`
  90 passed (exit 0).

### Skipped checks
- Full `npx vitest --run src/domains/map` includes `useUnitDrag.test.tsx`, which fails due to a
  parallel worker's in-progress Unit changes (out of scope; not touched here).

### Open questions
- None.

### Review fixes
- Removed unused CSS classes/keyframes for Icon/mirrorswap/Sundered/Seethe; deleted empty
  `bastionMoments` stub and its handler entry; removed stray blank line in HeroBoardFxLayer.
