---
id: T-0550
title: PAX content set loads the Discordant Stars map tiles d100-d123 and their planets (official unchanged)
status: done
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

A PAX game (and a PAX lobby's Milty / random map / map string) can use the 24 Discordant Stars map tiles and their
planets; an official game never sees them; DS factions and their homes stay out of both.

## Context

- Rules: `docs/rules/R67.md` "Discordant Stars map tiles" and `docs/rules/R60.md` (T-0549).
- Data: `assets/systems/d100.json`..`d123.json` and their 27 planets (`source: "uncharted_space"`); TI4 Lab aliases
  `4253-4276` already in the system files.
- Today the registry has one global source set (`src/core/registry.py:141-147`, `_collect` `:219-256`); planets are
  collected under `ComponentCategory.PLANET` (`:270-273`) so the PAX overlay could admit them, systems have no
  category (`:274-276`) so the overlay never admits a system. PAX plan: `src/core/variants.py:360-364, 392-406`
  (`admits`), `:537-596` (`empty_plan`, `pax_plan`, `pax_manifest`); config `assets/config/pax.json` (`cards` per
  category, `_doc` `:2-13`).
- Canonical source list only in `src/core/sources.py` (guards enforce it); `uncharted_space` is a known source in
  `assets/data/sources/sources.json`. Do not enable `uncharted_space` or `ds` globally in
  `assets/enabled_sources.json`.
- Frontend already has these tiles in `frontend/src/entities/data/systems.ts` (e.g. `:8978` `d100`).
- Milty tiers for them are added by T-0531 (`assets/data/milty/tile_tiers.json`).

## Steps

1. `src/core/registry.py`, `src/core/variants.py` - let the PAX plan admit systems (a `systems` category in
   `pax.json` `cards`, same `admits` rule as other categories) and the planets on them.
2. `assets/config/pax.json` - `cards.systems`: `d100`..`d123` -> `uncharted_space`; `cards.planets`: the 27 planets on
   those tiles -> `uncharted_space`; one `_doc` line.
3. `+tests/test_pax_ds_tiles.py` - PAX registry has the 24 systems and 27 planets, the official registry has none;
   no `ds`-source faction or `d01-d36` tile in either; `random_map_string` with a PAX registry can draw a `d1xx` tile
   (seeded); `parse_map_string` / `build_grid_from_map_string` accept `4261` -> `d110` in PAX and report it unknown in
   official; the 5 legendary planets load in PAX.
4. If an audit or guard lists components per content set (`uv run python -m src.audit`, `src.audit.gate`), make it
   pass; regenerate reports with their own `--write` command instead of editing them.

## Done when

- PAX registry: 24 DS tiles + 27 planets; official: zero. Tests above green; `src.audit` clean; ruff + mypy clean.
- Anti-vacuity: removing the systems admit path makes the PAX test fail.

## QA

```bash
uv run pytest -q tests/test_pax_ds_tiles.py tests/test_map_string.py tests/test_variants.py
uv run ruff check src/core/registry.py src/core/variants.py tests/test_pax_ds_tiles.py
uv run mypy src/core/registry.py src/core/variants.py tests/test_pax_ds_tiles.py
uv run python -m src.audit
```

## Out of scope

- Legendary abilities (T-0551, T-0552), lore (T-0553), Milty tiers (T-0531).
- DS factions, homes, any other DS / Uncharted Space content (exploration cards, relics, etc.).

## Result

Status: review. PAX loads exactly `d100`-`d123` (source `uncharted_space`) and their 27
planets; the official registry loads none of them and no `ds`-source faction/home (`d01`-`d36`)
in either set. `uncharted_space` already exists in `assets/data/sources/sources.json`
(read dynamically by `core/sources.py:known_source_ids`), so no source registration was
needed and `assets/enabled_sources.json` is unchanged (neither `uncharted_space` nor `ds`
enabled globally). Random maps and map strings draw/resolve the tiles through the caller's
registry (`random_map_string`, `resolve_tile_id`, `build_grid_from_map_string`); unknown in
official is reported by `unknown_tiles`. `tile_tiers(pax_registry)` does not raise (every
`d1xx` tile is tiered in `assets/data/milty/tile_tiers.json`, T-0531).

Changed files:
- `assets/config/pax.json` - `cards.systems` `d100`-`d123` and `cards.planets` (27 ids)
  -> `uncharted_space`; one `_doc` line (R67 67.15).
- `src/core/registry.py` - systems collected with `ComponentCategory.SYSTEM`, so the PAX
  overlay admits them exactly like planets.
- `src/core/components.py` (neighbour) - new address-only `SYSTEM = "systems"` category;
  required for the `pax.json` category parse and the overlay (systems had no category).
- `src/core/models.py` (neighbour) - `SystemDef` reads `null` list fields as `[]`; the DS
  files encode `"wormholes": null` where official files omit the key (PAX load crashed
  without this).
- `src/core/variants.py` - docstring only (the generic plan/`admits` path needed no logic
  change once systems carry a category).
- `tests/test_pax_ds_tiles.py` (new) - manifest selection, exact PAX/official tile+planet
  sets, no DS factions/homes, 5 legendary planets PAX-only, Milty pool+tiers (incl.
  `tile_tiers` not raising), `4261 -> d110` map-string/grid behaviour, seeded random map
  (PAX draws `d1xx`, official never), old-save round-trip without DS tiles.
- Guard/report neighbours (ticket Step 4; the new categories broke them): 
  `tests/test_pax_content_set.py` (resolve planets/systems from registry tables and
  `assets/<category>/`), `src/audit/pax_coverage.py` + `tests/test_pax_coverage.py`
  (coverage report is card-only; tiles/planets skipped with a comment),
  `scripts/gen_lore_template.py` (no lore row for tiles/planets),
  `tests/test_compliance_sweep.py` (PAX broken-set assertion scoped to the five DS
  legendary planets pending T-0551/T-0552; any other broken row still fails).

QA (run in this session, targeted only - no full suite):
- `uv run pytest -q tests/test_pax_ds_tiles.py tests/test_map_string.py tests/test_variants.py tests/test_milty_slices.py` -> 88 passed.
- `uv run pytest -q tests/test_pax_content_set.py tests/test_pax_coverage.py tests/test_gen_lore_template.py tests/test_excluded_components.py` -> 62 passed.
- `uv run pytest -q tests/test_compliance_sweep.py` -> 62 passed; `tests/test_text_vs_code.py` -> 17 passed; `tests/test_pax_catalogue_guard.py` -> 1235 passed.
- `uv run ruff check` on all changed py files -> clean. `uv run mypy` on the changed core/audit/test files -> clean (9 files).
- `uv run python -m src.audit` -> exit 0, "Wynik: OK".
- Skipped: full suite (per instructions; another builder runs it) and `src.audit.gate --write`
  (not regenerated; gate row B will truthfully show the 5 DS legendary planets broken until
  T-0551/T-0552 - director refreshes the gate).

### Anti-vacuity

- Reverted the systems admit path in `src/core/registry.py` (dropped the
  `ComponentCategory.SYSTEM` argument, edit-tool only) and ran
  `tests/test_pax_ds_tiles.py`: 4 failed, 6 passed - e.g.
  `assert resolve_tile_id("4261", pax) == "d110"` -> `AssertionError: assert None == 'd110'`
  (test_pax_ds_tiles.py:172) and the random-map draw found no `d1xx`. Restored -> green.
- Reverted the `SystemDef` null-list validator in `src/core/models.py`:
  `test_pax_registry_has_exactly_the_ds_tiles_and_their_planets` ERRORed with
  `ValidationError: wormholes Input should be a valid list [input_value=None]` at
  `src/core/registry.py:257`. Restored -> green.

Open questions: none. Note for the reviewer: `components.py`/`models.py` and the four
guard/report files above go beyond the literal in-scope list but are immediate neighbours
required by Step 1/Step 4 (category existence, DS data shape, guards enumerating manifest
categories).
