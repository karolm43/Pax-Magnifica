---
id: T-0550
title: PAX content set loads the Discordant Stars map tiles d100-d123 and their planets (official unchanged)
status: open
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
