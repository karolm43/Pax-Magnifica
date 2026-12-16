---
id: T-0649
title: PAX 1.1 objectives with new conditions - Make History, Become a Legend, Control the Borderlands, Populate the Outer Rim, Engineer a Marvel
status: open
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
