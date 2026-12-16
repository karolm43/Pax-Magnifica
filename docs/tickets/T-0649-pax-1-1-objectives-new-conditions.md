---
id: T-0649
title: PAX 1.1 objectives with new conditions - Make History, Become a Legend, Control the Borderlands, Populate the Outer Rim, Engineer a Marvel
status: done
owner: builder
scope: backend
created: 2026-12-16
---

## Goal

In a PAX game five public objectives follow their Black Spectrum Beta 0.1 texts: legendary/anomaly and edge
objectives only count systems with no other player's units, the edge objectives count your own home system and
need 4 / 6 systems, and Engineer a Marvel compares your flagships and war suns near Mecatol Rex and enemy homes
with your neighbors. The objective rack's progress shows the new counts.

## Context

- Rules: `docs/rules/R67.md` and `docs/rules_pax/C_objectives.md` after T-0648 (readings U4, P20, P21).
- New texts (set them verbatim in `assets/data/public_objectives/black_spectrum.json`):
  - `bsp_make_history`: "Have units in 3 non-home systems that contain legendary planets or anomalies and that do not contain other players' units."
  - `bsp_become_legend`: "Have units in 5 non-home systems that contain legendary planets or anomalies and that do not contain other players' units."
  - `bsp_control_borderlands`: "Have units in 6 non-Fracture systems that are on the edge of the game board and that do not contain other players' units."
  - `bsp_outer_rim`: "Have units in 4 non-Fracture systems that are on the edge of the game board and that do not contain other players' units."
  - `bsp_engineer_marvel`: "Have more flagships and war suns in systems that are adjacent to Mecatol Rex or to other players' home systems than each of 2 of your neighbors."
- Code (`src/core/objective_progress.py`): `_systems_with_units` 520-521, `_not_fracture` 1022-1023,
  `_no_other_players_units` 1026-1034, `_pax_legendary_or_anomaly` 1037-1049 (Make History / Become a Legend,
  decl 1540-1542, 1565-1567), `_pax_edge` 1063-1069 (Borderlands, excludes own home today, decl 1546-1548),
  `_pax_outer_rim` 1072-1079 (excludes own home today, decl 1571), `_pax_engineer_marvel` 1115-1128 (decl
  1558-1560, `_fixed_threshold(1)`), neighbour helper `_beats_n_neighbours` 1135-1145 (reuse for Engineer a
  Marvel, threshold 2), `src/core/neighbors.py:103-136`. Thresholds of the four count objectives come from the
  card text (`_text_number_threshold` 1005-1010, bound 1718-1722) - the data change moves them.
- Edge: `HexGrid.is_edge` `src/core/hex_grid.py:447-460`, designated edge `src/core/board_edge.py:33-54`.
- Tests: `tests/test_pax_objectives_public.py:125,135,173,206,234,631,670,744,1044-1136,1240-1320,1562`,
  `tests/test_pax_gate_objectives.py:608-713`, `tests/test_objective_progress.py:246`,
  `tests/test_objective_conditions.py:211`, `tests/test_pax_objectives_secret.py:1525-1615`,
  `tests/rulings_general/test_rulings_objectives.py`.
- Guards: `tests/test_ruling_coverage.py` (new ruling ids from T-0648 for these cards move from `pending` to a test).
- Depends on T-0647 (same test files) and T-0648 (readings).
- T-0648 dropped `C_objectives/become-a-legend/2` in PAX 1.1; remove or rewrite its citation at `tests/test_pax_objectives_public.py:1053`.

## Steps

1. `assets/data/public_objectives/black_spectrum.json` - the five texts above.
2. `src/core/objective_progress.py` - Make History / Become a Legend add `_no_other_players_units`; Borderlands and
   Outer Rim stop excluding your own home system and both require no other players' units; Engineer a Marvel
   counts, per player, flagships + war suns in systems adjacent to Mecatol Rex or to another player's home system
   (eliminated players' homes count) and is met when strictly above each of 2 neighbours (`_beats_n_neighbours`,
   threshold 2; fewer than 2 neighbours = not scorable, U4).
3. Tests in the files above - for each card a met / almost met / not met case; plus: a system holding another
   player's unit (ship, ground force, structure, coexisting) does not count; own home system counts for the two
   edge objectives; Engineer a Marvel with 1 neighbour is not scorable; a tie with a neighbour is not a win.
4. `tests/rulings_status.json` - the new ruling ids for these cards point to their tests.
5. `uv run python -m src.audit.pax_coverage --write`.

## Done when

- Each of the five objectives has met / almost met / not met tests in a PAX game; official versions unchanged
  (official objective tests green).
- The objective progress shown in web data equals the new counts (existing progress tests extended).
- `tests/test_ruling_coverage.py` green; `docs/PAX_COVERAGE.md` regenerated.

## QA

```bash
uv run pytest -q tests/test_pax_objectives_public.py tests/test_pax_gate_objectives.py tests/test_objective_progress.py tests/test_objective_conditions.py tests/test_pax_objectives_secret.py tests/rulings_general/test_rulings_objectives.py tests/test_ruling_coverage.py
uv run ruff check src/core/objective_progress.py tests
uv run mypy src/core/objective_progress.py
```

## Out of scope

- New PAX objectives (T-0650); number-only objectives (T-0647).
- Frontend objective rack look.

## Result

Changed files:

- `assets/data/public_objectives/black_spectrum.json` - the five Black Spectrum Beta 0.1 objective texts set verbatim.
- `src/core/objective_progress.py` - `_pax_legendary_or_anomaly` adds `_no_other_players_units`; `_pax_edge` drops `_not_my_home` and adds `_no_other_players_units` (so Borderlands/Outer Rim count own home and reject other units); `_pax_outer_rim` delegates; `_pax_engineer_marvel` uses per-player `_pax_marvel_count` through `_beats_n_neighbours(..., 2)` with `_fixed_threshold(2)`.
- `tests/test_pax_objectives_public.py`, `tests/test_pax_objectives_secret.py`, `tests/test_pax_gate_objectives.py`, `tests/test_objective_progress.py` - updated thresholds/cases, blocker matrix (ship, ground, structure, coexisting), own-home edge cases, Engineer a Marvel 1-neighbour/tie/target cases, card-text constants and web-data progress test; rewritten the dropped `C_objectives/become-a-legend/2` citation and removed it.
- `tests/pax_rulings_status.json` - moved the T-0648/T-0649 ruling ids for these cards from `todo` to their `@pax_ruling` tests; `C_objectives/become-a-legend/2` remains `not-engine`.
- `tests/test_relics.py` - immediate neighbour: the Tyrant's Lament test imported the PAX helper board and expected the old Engineer a Marvel progress; updated to the two-neighbour board (0 for Tyrant, 2 for flagship).
- `docs/PAX_COVERAGE.md` - regenerated with `uv run python -m src.audit.pax_coverage --write`.

QA (all in this session):

- `uv run pytest -q tests/test_pax_objectives_public.py tests/test_pax_gate_objectives.py tests/test_objective_progress.py tests/test_objective_conditions.py tests/test_pax_objectives_secret.py tests/rulings_general/test_rulings_objectives.py tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py tests/test_pax_literal_guard.py tests/test_pax_coverage.py` - **458 passed**.
- `uv run ruff check src/core/objective_progress.py tests` - no issues.
- `uv run mypy src/core/objective_progress.py` - no issues.
- `uv run pytest -q` on the four immediate-neighbour tests (`test_relics.py::test_tyrant_is_an_untyped_ship_never_a_flagship`, `test_pax_tech_faction.py::test_pax_dimensional_tear_is_an_anomaly`, `test_pax_unit_upgrades.py::test_pax_dimensional_tear_system_is_an_anomaly_for_make_history`, `test_pax_relics_a.py::test_nano_planet_is_legendary_for_objectives_shard_and_winnu`) - **4 passed**.
- `uv run python -m src.audit.pax_coverage --write` - regenerated `docs/PAX_COVERAGE.md`.

Skipped: full suite (per instruction - another builder shares the CPU); frontend QA (backend-only ticket).

### Anti-vacuity

- Legendary/anomaly P20: reverted `_pax_legendary_or_anomaly` to omit `_no_other_players_units`; `test_become_legend_other_players_units_disqualify_the_system` failed at `tests/test_pax_objectives_public.py:1159` (`assert 1 == 0`), `test_make_history_any_unit_kind_and_shared_system` failed at `tests/test_pax_objectives_secret.py:1567` (`assert 1 == 0`). Restored and green (full run above).
- Edge P20/own home: reverted `_pax_edge`/`_pax_outer_rim` to the old bodies; `test_control_borderlands_homes_gate_and_nexus_on_the_edge` failed at `tests/test_pax_objectives_public.py:1377` (`assert 3 == 4`), `test_populate_the_outer_rim_edge_homes_and_creuss_gate` failed at `tests/test_pax_gate_objectives.py:629` (`assert 3 == 4`), three `test_other_players_units_disqualify_a_counted_system[*-control_borderlands]` cases failed at `tests/test_pax_objectives_public.py:1778` (`assert 1 == 0`). Restored and green.
- Engineer a Marvel condition: reverted `_pax_engineer_marvel` to the old single-found-boolean body (threshold left at 2); `test_engineer_marvel_needs_two_neighbours_strictly_beaten` failed at `tests/test_pax_objectives_public.py:1726` (`assert 1 == 2`), `test_engineer_marvel_adjacent_to_mecatol_or_another_home` failed at `tests/test_pax_objectives_public.py:1673` (`assert 1 == 2`), `test_engineer_marvel_counts_an_eliminated_players_home` failed at `tests/test_pax_objectives_public.py:721` (`assert 1 == 2`). Restored and green.
- Engineer a Marvel threshold: reverted `_fixed_threshold(2)` to `_fixed_threshold(1)`; `test_engineer_marvel_needs_two_neighbours_strictly_beaten` failed at `tests/test_pax_objectives_public.py:1713` (`assert (1 == 1 and 1 == 2)`). Restored and green.
- Card-text data: reverted all five texts in `assets/data/public_objectives/black_spectrum.json`; `test_pax_1_1_card_texts_for_the_five_changed_objectives` failed at `tests/test_pax_objectives_public.py:780` (`make_history` mismatch), `test_thresholds_read_from_the_pax_card_text` failed at `tests/test_pax_objectives_public.py:746` (`assert 5 == 6`), `test_pax_web_data_shows_the_new_objective_counts` failed at `tests/test_objective_progress.py:179` (`assert 3 == 4`), `test_populate_the_outer_rim_fracture_system_does_not_count` failed at `tests/test_pax_gate_objectives.py:713` (`assert 3 == 4`). Restored and green.

Open questions: none.
