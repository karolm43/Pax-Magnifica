---
id: T-0698
title: Frontend systems mirror generated from assets/systems (stale tile names like "Luthien IV" fixed at the source)
status: done
owner: builder
scope: mixed
created: 2026-12-17
---

## Goal

Every tile name, alias, wormhole, tile back and source the player sees in the viewer (map tooltips, system dossier,
search, battle and tactical windows, Activity) matches the asset data the backend uses. Today tile 110 reads
"Horizon/El'Nath/Luthien IV" while the planet is "Luthien VI", tile 13 says "N'orr" instead of "Sardakk", and the
Thunder's Edge tile `silver_flame` is missing from the viewer.

## Context

- Bug under the freeze rule (wrong data in a built feature); found in the T-0671 shots (QUEUE Backlog 2026-12-17).
- `frontend/src/entities/data/systems.ts` is hand-kept: header (`:2`) claims generation from a Java path that does
  not exist; one export `systems: TileData[]` (`:6`), 631 entries. Type `TileData` at
  `frontend/src/entities/data/types.ts:28-50`; `flavourText` is hand-written (comment `:31`) and is the only
  field not derivable from assets (25 non-empty entries, e.g. tiles 17, 39-50, 77-81, 94, 113, 114,
  `fracture2/3/5/6`).
- Consumers: `frontend/src/entities/lookup/systems.ts:1` (`tilesById`, `getTileById`, `systemDisplayName`, used by
  ~35 files), `frontend/src/domains/game-shell/components/GameEventPanel/eventFormatting.ts:5`,
  `frontend/src/entities/geometry/tileBackdropFilter.test.ts:2`.
- Assets: `assets/systems/*.json` (698 files, one object each), fields map 1:1 by name onto `TileData`; loaded
  by the backend via `src/config.py:34` (`SYSTEMS_DIR`) -> `src/core/registry.py:278`.
- Precedent (T-0405): `scripts/gen_frontend_mirrors.py` - `MirrorSpec` list (`:68-99`), source filter
  (`:277-288`: `config.load_enabled_sources()`, `select_entries(...)` from `src/core/component_loader.py`),
  emits only the fields of the frontend type parsed from `types.ts` (`:135-152`), **preserves frontend-only
  values from the existing mirror by id** (`:257-274`, `:321-334`). Sync guard `tests/test_frontend_mirrors_sync.py`
  (`:25-41` spec list, `:58-65` equality, `:68-76` enabled sources).
- Mismatches found (explore, 2026-12-17): 13 system names (110, 118, 13, 78, 92, 92new, 93, 93new, 94, 94new, 95,
  96a, 96b - the asset wins: e.g. "Ahk Creuxx - Rebellion", "Empty System", "The Sorrow - Rebellion"); aliases on
  103, 104, 110, 111, br5, fracture1-7; source on ba1-ba8 (`wftv`) and br1-br6 (`blue_reverie`);
  `shipPositionsType` 113 (`TYPE05`); `tileBack` 0g (`green`), cpti20atropos (`fracture`); wormholes `[None]` ->
  `[]` on ~27 tiles and cpti20atropos/fracxus/lachesis `OMEGA`; `hasEgress` cpti20fracxus.
- **Source scope decision (director):** the mirror today carries 401 entries from disabled sources (DS,
  Uncharted Space, Eronous, ...) and the PAX/DS Codex and drafts may read them. Do **not** trim to enabled sources
  in this ticket: emit every asset system whose `source` is enabled **or** already appears in today's mirror, plus
  `silver_flame` (enabled `thunders_edge`, missing today). The 5 ids with no asset (`as01`..`as05`, source
  `eronous`) are dropped - grep `frontend/src` first and report any reference.
- The sync test's "every source is enabled" check does not apply to this mirror; assert instead that every emitted
  id has an asset file and every enabled-source asset is emitted.

## Steps

1. `scripts/gen_frontend_mirrors.py` - add a systems spec (or a small dedicated function in the same script)
   reading `assets/systems/`, with the source scope above, sorted stably, preserving `flavourText` by id, and a
   correct header comment naming the script. Reuse the existing `type_fields` / render helpers.
2. `frontend/src/entities/data/systems.ts` - regenerated, never hand-edited again.
3. `tests/test_frontend_mirrors_sync.py` - systems case: file equals generator output; every id has an asset;
   every enabled-source asset id is present; tile 110 name contains "Luthien VI".
4. Frontend tests that assert an old tile name (grep `Luthien IV`, `N'orr`, `(Crimson)`, `Void` in
   `frontend/src/**/*.test.*` and `frontend/e2e/**`) updated to the asset names.

## Done when

- `uv run python scripts/gen_frontend_mirrors.py` leaves `systems.ts` unchanged on a second run.
- `uv run pytest -q tests/test_frontend_mirrors_sync.py` green with the systems case.
- Frontend type-check and lore/map tests green; tile 110 shows "Luthien VI".

## QA

```bash
uv run pytest -q tests/test_frontend_mirrors_sync.py
uv run ruff check scripts/gen_frontend_mirrors.py tests/test_frontend_mirrors_sync.py
uv run mypy scripts/gen_frontend_mirrors.py tests/test_frontend_mirrors_sync.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/entities src/domains/map src/domains/game-shell
```

## Out of scope

- Planet mirror and planet names; system/planet lore in `cardLore.ts` (T-0695); trimming disabled sources;
  adding `isFracture` / `hasIngress` to `TileData` (Backlog if a consumer needs them).

## Result

- Changed files: `scripts/gen_frontend_mirrors.py` (new `render_systems()` +
  `systems.ts` in `render_all()`; preservation parser now also reads the old
  quoted-key format and a last entry without trailing comma, which had dropped
  `yellowblank` on the first run - fixed and regenerated), `frontend/src/entities/data/systems.ts`
  (regenerated only, 631 -> 627 entries), `tests/test_frontend_mirrors_sync.py`
  (systems case). No `src/core` touched; other mirrors byte-unchanged.
- Scope implemented exactly as decided: emitted iff asset `source` enabled OR id
  already in the previous mirror OR `silver_flame` (T-0698 constant). This keeps
  ba1-ba8/br1-br6 with their corrected asset sources (`wftv`/`blue_reverie`) and
  every other previously shown tile; 71 disabled-source assets never in the mirror
  stay out. `flavourText` preserved by id (25 non-empty entries verified identical
  by id against HEAD; only the dropped as01-as05 flavour entries are gone).
- `as01`..`as05` grep in `frontend/src`: references existed only inside
  `systems.ts` itself (no other file); dropped as instructed. Generated names now
  include tile 110 "Horizon/El'Nath/Luthien VI", tile 13 "... - Sardakk" and
  `silver_flame` present.
- Frontend test/e2e grep for old tile names (`Luthien IV`, `N'orr` tile name,
  `(Crimson)`, `Void`): no test or e2e assertion used an old systems.ts tile name
  (remaining hits are unrelated faction/lore/unit names), so no frontend test needed edits.

### QA

- `uv run python scripts/gen_frontend_mirrors.py` twice (+hash check after final
  edits): SHA256 of `systems.ts` identical across runs
  (`9BF9DE24...B3C397`, `unchanged_on_rerun=True`); `git diff` shows only
  `systems.ts` changed under `frontend/src/entities/data/`.
- `uv run pytest -q tests/test_frontend_mirrors_sync.py`: 33 passed.
- `uv run ruff check scripts/gen_frontend_mirrors.py tests/test_frontend_mirrors_sync.py`: All checks passed.
- `uv run mypy scripts/gen_frontend_mirrors.py tests/test_frontend_mirrors_sync.py`: Success, no issues.
- `npx tsc --noEmit -p tsconfig.app.json` (frontend): clean, exit 0.
- `npx vitest --run src/entities src/domains/map src/domains/game-shell`: 179 files, 1231 tests passed.
- Skipped: none of the ticket QA; full backend suite and e2e not run (out of ticket QA scope).

### Anti-vacuity

- Temporarily edited tile 110's name in `systems.ts` back to
  `Horizon/El'Nath/Luthien IV` (edit tool only, no git revert), ran
  `uv run pytest -q tests/test_frontend_mirrors_sync.py -k systems`:
  2 failed - `test_systems_mirror_matches_generator`
  (`systems.ts is stale`, Luthien VI/IV diff) and `test_systems_tile_110_name`
  (`assert 'Luthien VI' in "Horizon/El'Nath/Luthien IV"`); 1 passed.
- Restored the name with the edit tool and re-ran the full sync file: 33 passed.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes (SHOULD_FIX + 3 NITs):

- SHOULD_FIX (silent-shrink): `render_systems()` now raises `ValueError` with a
  clear message when `systems.ts` is missing ("...is missing; refusing to
  regenerate systems.ts from enabled sources only...") or parses to zero entries
  ("...parses to zero entries; refusing..."), instead of silently emitting the
  enabled-only 231-entry mirror. Independent test guard: pinned floors in
  `test_systems_mirror_covers_assets` - total >= 627 and kept disabled-source
  >= 396 (231 enabled + 396 kept, pinned at T-0698 generation; lowering a pin
  must be a deliberate edit). New
  `test_systems_generator_refuses_missing_or_empty_mirror` covers both raises
  via a tmp `DATA_DIR`.
- NIT: asset `imageURL` in `render_systems()` now goes through
  `_local_image_url` (via a `SYSTEMS_SPEC` MirrorSpec), like the other mirrors.
  No asset currently carries `imageURL`, so `systems.ts` output is byte-identical
  (SHA256 unchanged, see QA).
- NIT: `frontend/src/entities/data/types.ts:31` comment now states flavourText is
  preserved by id by `scripts/gen_frontend_mirrors.py` on regeneration.
- NIT: `frontend/e2e/audit/windowChecks.test.ts:574` stale label
  `301 · Ordinian/Revelation (Bastion)` -> `301 · Ordinian/Revelation - Bastion`
  (tile 92's current asset name).

#### Attempt 2 QA (rerun in full)

- Generator twice (+ hash): SHA256 identical across runs and unchanged from
  Attempt 1 (`9BF9DE24...B3C397`, `hash_equal=True`).
- `uv run pytest -q tests/test_frontend_mirrors_sync.py`: 34 passed.
- `uv run ruff check scripts/gen_frontend_mirrors.py tests/test_frontend_mirrors_sync.py`: All checks passed.
- `uv run mypy scripts/gen_frontend_mirrors.py tests/test_frontend_mirrors_sync.py`: Success, no issues.
- `npx tsc --noEmit -p tsconfig.app.json`: clean, exit 0.
- `npx vitest --run src/entities src/domains/map src/domains/game-shell`: 179 files, 1231 tests passed.
- `npx vitest --run e2e/audit/windowChecks.test.ts`: 59 tests passed.
- Skipped: none of the requested QA. `src/core` untouched; not committed.

#### Attempt 2 anti-vacuity

- Temporarily removed the kept disabled-source `ba1` (source `wftv`) entry from
  `systems.ts` (edit tool only). The generator-equality test still passed (the
  generator derives kept ids from the trimmed file - exactly the reviewer's
  hole), but `test_systems_mirror_covers_assets` went red:
  `AssertionError: systems.ts shrank to 626 entries (pinned floor 627)... assert 626 >= 627`
  (1 failed, 33 passed).
- Restored `ba1` with the edit tool (file SHA256 back to `9BF9DE24...B3C397`)
  and re-ran: 34 passed. The missing/empty raise is covered by the new
  refusal test above (tmp `DATA_DIR`, no real file touched).
