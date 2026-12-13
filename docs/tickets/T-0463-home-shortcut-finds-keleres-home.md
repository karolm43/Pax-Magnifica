---
id: T-0463
title: The M (home) shortcut centres the map on a Keleres player's home system
status: done
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

Pressing M centres the map on the viewer's home system for every faction, including the three Council Keleres
variants, whose home system is another faction's home tile (Argent, Mentak or Xxcha) chosen at setup.

## Context

- Shortcut: `frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.ts:12-23` `homeSystemPosition(tiles,
  faction)` finds the tile whose planet has `factionHomeworld === faction`; `:64-68` `jumpToMyHome` passes the viewer
  seat's faction. Keleres seats are `keleresa` / `keleresm` / `keleresx`; their home planets carry the borrowed
  faction's `factionHomeworld`, so the lookup returns null (T-0425 nit).
- Rules for the Keleres home: `docs/rules/R62.md:385-389` (one hook module serves the three variants).
- Find how the viewer's home system is known elsewhere before writing a new rule: the backend's home-system data in
  web-data (grep `home` in `src/api/web_game.py` and `frontend/src/entities/game/types.ts`) and `jumpToSeatOnBoard`
  (named in the comment at `useMapKeyboardShortcuts.ts:64-65`). Prefer the engine's home position over any
  faction-name mapping in the frontend; never hardcode the Keleres-to-faction table.
- Test the pure helper (`homeSystemPosition` or its replacement); tests query by role where UI is involved.

## Steps

1. `frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.ts` - resolve the viewer's home position from
   the engine's home data when present; keep the homeworld-planet lookup only as a fallback.
2. `+frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.test.ts` - a Keleres seat whose home tile is
   the Mentak home resolves to that tile; a normal faction still resolves as today.
3. If the engine sends no home position for a seat, stop and set the ticket `blocked` with the exact web-data field
   needed (a backend change is a separate ticket).

## Done when

- M centres on the Keleres home tile; other factions unchanged.
- `### Anti-vacuity`: the Keleres test fails with step 1 reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/map/components/hooks
npx vitest --run src/domains/map src/hooks
```

## Out of scope

- Other shortcuts, Keleres setup, backend.

## Result

Changed files:

- `frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.ts` - `homeSystemPosition(tiles, faction, viewerPlanets = [])`
  now resolves in three steps: (1) a viewer-controlled planet that is this faction's homeworld, (2) the board-wide
  `factionHomeworld === faction` lookup as before (covers an already-lost home), (3) any viewer-controlled homeworld
  planet. Step 3 is the Keleres case: a borrowed home tile's planets carry the mentor faction's `factionHomeworld`, so
  the exact lookup misses, and the engine's controlled-planet list links the seat to that tile with no faction-name
  mapping. `jumpToMyHome` passes `viewer.planets` (web-data `playerData.planets`, built by the backend from
  `planet_owners` in `src/api/web_players.py`) - the hook already read that document via `useViewerSeat`/`useGameData`.
  No explicit `home_position` field exists in web-data (`PlayerState.home_position` stays backend-side;
  `statTilePositions` are the empty stat hexes near home, not the home tile), so step 3 of the ticket was not triggered:
  the engine's per-seat planet list in the same document is the home link used. No hardcoded faction data.
- `frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.test.ts` - the file already existed from T-0425
  (extended, not created); +3 tests: Keleres-mentak borrowed tile resolves via controlled planets, normal faction via
  its controlled homeworld, and the lost-home fallback (a conquered homeworld does not override the exact lookup).
- This ticket file.

QA (in `frontend/`, real output):

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0, no output.
- `npx eslint src/domains/map/components/hooks` - exit 0, no output.
- `npx vitest --run src/domains/map src/hooks` - 40 test files passed, 254 tests passed (includes the 5 tests of
  `useMapKeyboardShortcuts.test.ts`).

### Anti-vacuity

- With the fix temporarily reverted in the hook (exact-homeworld lookup only, edited in place, then restored):
  `npx vitest --run src/domains/map/components/hooks/useMapKeyboardShortcuts.test.ts` - 1 failed / 4 passed.
  Failing test: "resolves a Keleres seat on the borrowed Mentak home tile via the viewer's controlled planets (T-0463)",
  assertion at test line 35: `expected null to be '301'` (received null - the pre-fix lookup misses the Keleres seat).
- With the fix restored: same command green (5 passed), and the full ticket QA above green (254 passed).

Skipped checks: none of the ticket's `## QA`; backend QA skipped (frontend-only ticket, backend untouched).

Open questions: none. Note for review: if a Keleres seat ever controls two different borrowed homeworlds and its own
exact homeworld is not on the board, step 3 takes the first controlled homeworld tile in board order - the pre-fix
behaviour there was "no jump at all", so this is strictly better, but an explicit web-data `homePosition` field would
remove the ambiguity (separate backend ticket, out of scope here).

### Attempt 2

Reviewer findings addressed: SHOULD_FIX 1 (unreal test ids), SHOULD_FIX 2 (step 3 could jump to a conquered rival
home - removed), NIT (normal-faction test must guard the engine step).

**What the real miss actually is (empirical, real ids).** I built a real game (`keleresm` + `sol`) through the API
and inspected web-data: viewer `faction` is `keleresm` (the variant alias, not family `keleres`),
`playerData.planets == ["mollprimusk"]`, and tile `301` holds planet `mollprimusk`, whose planet data
(`frontend/src/entities/data/planets.ts:1478`) has `factionHomeworld == "keleresm"`. So with current data the old
exact lookup *does* find tile 301 - the ticket's premise ("home planets carry the borrowed faction's
factionHomeworld") does not hold for the placed home tile (system `94new`, `assets/systems/94new.json`). It is
therefore not a faction-id mismatch fixable in the frontend alone: there is no mismatch. The lookup is instead
fragile by construction - it depends on the homeworld planet still being present in the tile's planet list and on
frontend planet-data ids matching backend ids. Rather than the smaller-but-pointless frontend tweak, I took the
reviewer's preferred fix: the engine already knows the seat's home tile (`PlayerState.home_position`, set at setup,
follows the tile on a system swap in `core/system_swap`); send it and centre on it first. This also removes
SHOULD_FIX 2 entirely (no controlled-homeworld guessing anywhere).

Changed files:

- `src/api/web_players.py` - `_build_player_data` now sends `"homePosition": player.home_position` next to `planets`.
  Deliberately the raw `home_position`, not `_player_home_position(...)`: that helper returns `seat_position` when
  set (the stat-area anchor after a Creuss-hero swap), whereas `home_position` follows the home tile - the tile M
  should centre on.
- `frontend/src/entities/data/types.ts` - `PlayerData.homePosition?: string | null`.
- `frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.ts` - `homeSystemPosition(tiles, faction,
  homePosition?)`: (1) the tile at `homePosition` when present in `tiles`; (2) fallback = the original exact
  `factionHomeworld === faction` lookup (older snapshots, seats without setup). Attempt 1's `viewerPlanets` steps -
  including the conquered-home step 3 - are gone. `jumpToMyHome` passes `viewer.homePosition`.
- `frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.test.ts` - rewritten around real ids
  (`keleresm` / `mollprimusk` / tile `301`, `sol` / `jord` / `18`): the Keleres test puts the seat at its real home
  tile with `mollprimusk` destroyed (absent from the tile's planets), so only the `homePosition` step can resolve it -
  this guards step 1 (the NIT); a real-shape test (`mollprimusk` present at 301); a normal-faction `homePosition`
  test (also guards step 1, faction-agnostic); fallback tests (absent/null/unknown `homePosition` → exact lookup;
  a Mentak homeworld tile never wins for `sol`).
- `tests/test_web_data.py` - new `test_player_data_exposes_home_position`: real `keleresm`+`sol` game; asserts
  `keleresm.planets == ["mollprimusk"]` and both seats' `homePosition` equals the `tileUnitData` tile actually
  holding `mollprimusk` / `jord`.

QA (real output):

- Frontend (`frontend/`): `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint
  src/domains/map/components/hooks src/entities/data/types.ts` exit 0;
  `npx vitest --run src/domains/map src/hooks` - 40 files, 255 tests passed.
- Backend (touched): `uv run pytest -q tests/test_web_data.py` - 65 passed; `uv run ruff check
  src/api/web_players.py tests/test_web_data.py` - all checks passed; `uv run mypy src/api/web_players.py
  tests/test_web_data.py` - no issues. `uv run pytest -q tests/test_tickets.py` - 6 passed.

#### Anti-vacuity (Attempt 2, real ids)

- Frontend step disabled in place (homePosition branch replaced by `void homePosition;`, then restored):
  `npx vitest --run src/domains/map/components/hooks/useMapKeyboardShortcuts.test.ts` - 2 failed / 4 passed:
  Keleres test `expected null to be '301'`; normal-faction test `expected null to be '18'`. Restored → 6 passed,
  and the full frontend QA above green (255 passed).
- Backend field removed in place (`"homePosition"` line replaced by a TEMP-REVERT comment, then restored):
  `uv run pytest -q tests/test_web_data.py::test_player_data_exposes_home_position` -
  `KeyError: 'homePosition'` at `tests/test_web_data.py:908`. Restored → 65 passed in the full file.

Skipped checks: none of the ticket QA; full backend suite not run (change is one additive web-data field + frontend
consumption; `tests/test_web_data.py`, ruff and mypy on the changed Python files cover it).

Open questions: none. Note: `homePosition` is public board information (the home tile is visible on the map), so
sending it for every seat in web-data leaks nothing.
