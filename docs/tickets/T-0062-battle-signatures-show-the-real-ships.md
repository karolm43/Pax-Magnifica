---
id: T-0062
title: Battle signatures show the ships that really took part
status: done
owner: builder
scope: mixed
created: 2026-12-04
---

## Goal

Ambush shows two cruisers when two cruisers fired, the L1Z1X hero shows the ships that really moved, and Exotrireme, Technological Singularity and Devour show the unit that was destroyed
instead of a plain silhouette.

## Context

- Open points of T-0057 (`## Result`, "For the orchestrator"). Data path and field `units`: T-0058; `victim`: T-0060; facts of a hero entry (`hero_units` of Yin): T-0060.
- Ambush: the note in `src/core/hooks/factions/mentak.py:202` has no `units`; the glyph draws them already when they are there.
- The glyphs `exotrireme`, `singularity` and `devourmaw` in `frontend/src/shared/ui/SignatureMarks/SignatureMarks.tsx` draw a neutral silhouette for the enemy ship.
- A note is public: only units that everybody sees.

## Steps

1. Ambush: `units` = the ships that rolled (at most 2), in the order of the roll.
2. Hero of L1Z1X: flagship and dreadnoughts that really moved, as public facts of the entry like `hero_units`; the mark draws these (at most 3), an old entry as today.
3. `exo2`, `technological_singularity`, `devour`: the destroyed or captured units and their owner in the note (a new optional field, if `units` already means "placed"), and the
   glyph draws the real sprite in the owner's colour where the silhouette is now, same size, place and beats, never rotated. Several units: the first two.
4. `docs/rules/R64.md` 64.5: the field. Tests per hook, fact, moment and glyph (with the data, and an old entry without).

## Done when

- The tests are green; stills of all five in `frontend/test-results/T-0062/`, Ambush with two cruisers and with two destroyers.

## QA

```bash
uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py
uv run pytest -q -n auto --dist worksteal tests/factions
uv run ruff check <changed python files>
uv run mypy <changed python files>
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/shared/ui/SignatureMarks
npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui src/domains/battle
```

## Out of scope

- A changed drawing, size or timing; `domains/tutorial`, `domains/agenda`; flight, volley and layout of the battle window.

## Result

Status: `review`. All four steps are in and the ticket QA block is green.

### Backend

- `core/ability_notes.py`: `note` / `note_point` take an optional `lost` (`dict[str, int]`), kept in
  the entry only when given; docstring names it next to `units`/`victim`. `core/activity.py`:
  `ActivityFact.lost`, filled from the note.
- `core/activity.py`: a hero effect's `hero_ships` becomes `hero_ship` facts (value = base type,
  `delta` = count), the same way `hero_units` becomes counted `hero_planet` facts.
- `mentak.ambush`: the note's `units` are the ships that really rolled (base type + count, in the
  roll order: two cruisers stay two cruisers).
- `l1z1x.dark_space_navigation`: records a silent public effect `leaders:l1z1xhero:warp` with
  `hero_ships` = the flagship / dreadnoughts that really moved into the chosen system (flagship
  first); ships already standing there are not counted.
- `sardakk.exotrireme`: the note carries `lost` (the enemy ships chosen) and `victim` (their owner).
- `nekro.technological_singularity`: `apply_gain` forwards `lost` (the destroyed unit + count) and
  `victim` to every branch of the gain note.
- `capture.note_capture`: every capture note now carries `lost` (the captured base type + count) and
  `victim` (its owner), so Cabal's Devour names the ship it swallowed.

### Frontend

- `boardQueries.ts`: `ActivityFact.lost`.
- `keyMoments.ts`: the signature moment carries `lost` (summed over several notes of one component);
  the hero moment carries `heroShips` from `hero_ship` facts.
- `KeyMomentStage.tsx`: passes `lost` to the battle run and `heroShips` to the map run.
- `battleSignatureStore.ts` / `BattleSignatureFx.tsx`: `BattleFxRun.lost`; the rival owner gets its
  sprite keys, so the shared glyph draws the real ships in the victim's colour.
- `shared/ui/SignatureMarks`: `exotrireme`, `singularity` and `devourmaw` draw the note's `lost`
  units where the silhouette stood (first two for Exotrireme), same size/place/beats, no heading;
  an old entry without `lost` keeps the silhouette. The Ambush comment now says the note names the
  rolled ships.
- `HeroFxMarks.tsx` / `HeroBoardFxLayer.tsx` / `heroBoardFx.ts`: `heroShips` wins for the L1Z1X
  `warp` mark (base types translated to sprite keys, at most 3); an old entry keeps the board's own
  flagship/dreadnoughts.
- `ActivityPanel/describeActivity.tsx`: `hero_ship` is animation-only (no feed line), like
  `hero_planet`.
- `/dev/fx` (`DevFxPage.tsx`, `DevFxPage.catalog.ts`): the catalogue's Ambush note is two cruisers,
  `?units=destroyer:2` plays the other option; Exotrireme/Singularity/Devour get mock `lost`/victim;
  the L1Z1X hero gets `heroShips`; the battle still honours `?units=`.

### Tests

- `tests/test_activity.py`: `test_ability_note_carries_the_units_it_destroyed`,
  `test_hero_ship_facts_name_the_ships_that_moved`.
- `test_mentak.py` (`test_ambush_notuje_statki_ktore_rzucaly`), `test_l1z1x.py`
  (`test_dark_space_navigation_notuje_statki_ktore_sie_ruszyly`), `test_sardakk.py` (exo note),
  `test_nekro.py` (singularity note), `test_cabal.py` (devour note).
- `signatureMoments.test.ts` (lost summed + old entry null), `keyMoments.test.ts` (hero_ship),
  `SignatureMarks.test.tsx` (each of the three glyphs with data and old entry, victim colour, no
  rotation), `BattleSignatureFx.test.tsx` (exo real sprites + old silhouette),
  `heroFxStage.test.tsx` (hero ships win over the board, cap 3).

### QA (this session, real output)

- `uv run pytest -q tests/test_signature_fx_guard.py tests/test_activity.py tests/test_tickets.py` -
  70 passed.
- `uv run pytest -q -n auto --dist worksteal tests/factions` - 1752 passed.
- `uv run ruff check <13 changed py files>` - All checks passed.
- `uv run mypy <13 changed py files>` - Success: no issues found.
- `npx tsc --noEmit -p tsconfig.app.json` - clean.
- `npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers
  src/shared/ui/SignatureMarks src/domains/battle/BattleSignatureFx.tsx src/domains/battle/BattleSignatureFx.test.tsx
  src/domains/battle/battleSignatureStore.ts` (plus `describeActivity.tsx`) - clean.
- `npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui
  src/domains/battle` - 78 files, 609 tests passed.

### Pictures (`frontend/test-results/T-0062/`, own servers :8190 / :5390, stopped after)

`ambush-two-cruisers.png` (two cruiser sprites), `ambush-two-destroyers.png` (two destroyer sprites),
`l1z1x-hero-ships.png` (flagship + two dreadnoughts tearing in), `exotrireme-enemy-ships.png`
(a cruiser and a destroyer in red), `singularity-destroyed-ship.png` and
`devour-captured-ship.png` (a red destroyer where the silhouette stood). DOM probes:
`[ca, ca]`, `[dd, dd]`, `[fs, dn, dn]`, `[ca, dd]` (red), `[dd]` (red), `[dd]` (red); no sprite
rotated, no console or page errors. `shoot.mjs` is the still script.

### Skipped

- `npm run e2e` (forbidden in this ticket).
- `npm run build`: no asset, import of an asset or Vite config changed.
- A real engine battle driven through the battle window: the stills use `/dev/fx` over the
  production layers; the data path is covered by the hook and activity tests.
- Sounds by ear: no timing or sound of a recipe changed.
- The Vite dev server crashed once on `frontend/fix.py` being locked (EBUSY) after the stills were
  taken; the same file is another session's, not caused by this ticket.

### Open questions

- None blocking. `lost`/`victim` are public board facts only (the units everybody saw destroyed or
  captured). `note_capture` adds them to every capture note, not only Devour; no other signature
  reads them yet.
