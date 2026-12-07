---
id: T-0200
title: Firmament/Obsidian ruling fixes - Seethe, Extract, The Sowing, Malevolency, Myru Vos
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

The Firmament/Obsidian components follow our rulings: Seethe never captures the Obsidian's own units, its return is
optional and may put ground forces in space; Extract never offers unit upgrades; The Sowing counts secrets scored
through Plots Within Plots; Malevolency's mandatory reveal always happens and is public; Myru Vos protects only the
ships that moved.

## Context

- Rulings: `docs/rules_pax/F_firmament.md` (`## Seethe` incl. [U] user 2026-12-07 points, `## Extract`,
  `## o The Sowing (Breakthrough)`, `## x Malevolency (Promissory Note)`, `## o Myru Vos (Agent)`) and
  `docs/rules_pax/C_promissory_notes.md#Malevolency`.
- Engine gaps: Seethe own units `src/core/hooks/firmament_pax.py:663-678`, `src/core/capture.py:137-139`; forced return
  `firmament_pax.py:852-862`, `seethe_status_pax` ~`:904`; space return `firmament_pax.py:804-809`, `:928`,
  `capture.py:361`; Extract `firmament_pax.py:528-544` vs `src/core/technology.py:46`; Sowing
  `src/core/hooks/factions/firmament.py:1446-1452` misses `objectives.plot_scored` (`src/core/objectives.py:533-546`);
  Malevolency `factions/firmament.py:1340-1353`; Myru Vos `factions/firmament.py:845-848`, `src/core/space_cannon.py:726-729`.
- Lane B (owns `firmament_pax.py`, `factions/firmament.py`, `capture.py` tonight).

## Steps

1. Seethe: capture skips the capturer's own units; the status return is an optional offer; a returned ground force may
   go to a planet the Obsidian controls in that system or its space area (capacity rules as for placement).
2. Extract: exclude unit upgrades (central `technology` type check).
3. The Sowing: read the Firmament's scored secrets including plot-scored ones (read-only helper in `objectives`).
4. Malevolency: the reveal happens with an empty fleet pool (removes nothing) and publishes a feed note.
5. Myru Vos: immunity only for the ships that moved in that movement.
6. Tests: `tests/test_pax_gate_plots.py`, `tests/test_pax_capture.py`, `tests/test_pax_mechs_breakthroughs.py`,
   API flows in `tests/factions/test_flows_firmament.py`; Activity lines; remove the stale `âš ď¸Ź ASSUMPTION 62.30`
   comment at `factions/firmament.py:261` (now [U]).

## Done when

- Every listed gap is gone from `F_firmament.md` / `C_promissory_notes.md` (edit the gap entries when fixed).

## QA

```bash
uv run pytest -q tests/test_pax_gate_plots.py tests/test_pax_capture.py tests/test_pax_mechs_breakthroughs.py tests/factions/test_flows_firmament.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/hooks/firmament_pax.py src/core/hooks/factions/firmament.py src/core/capture.py src/core/space_cannon.py
uv run mypy src/core/hooks/firmament_pax.py src/core/hooks/factions/firmament.py src/core/capture.py src/core/space_cannon.py
```

## Out of scope

- Assail flagship copy and Enervate per puppet (T-0201); `frontend/**`.

## Result

### Changed files

- `src/core/hooks/firmament_pax.py` â€” Seethe reveal skips the Obsidian's own units; the status
  return is an optional offer (`optional=True`); a ground force returns to a planet the Obsidian
  controls **or** to a space area with capacity for its own type. The form now has ONE pair field
  per captured type (`ships`, `ground:<base_type>`, `take_ships`, `take_ground:<base_type>`), so a
  type is never paired with a zone that fits only another type; `seethe_zones` and the seethe
  helpers take the `registry` argument instead of reaching for `_registry()`. Extract skips unit
  upgrades.
- `src/core/hooks/factions/firmament.py` â€” Malevolency's holder condition no longer needs a fleet
  token and the (official-version) status clause writes a public note ("removes 1 â€¦" / "the fleet
  pool is empty"); Myru Vos records the ships that moved (`SHIPS_MOVED` â†’ `MYRU_EFFECT.data["ships"]`)
  and answers the space-cannon immunity per ship type only (no whole-fleet fallback for a missing
  type); `_shared_secrets` reads `objectives.secrets_scored`; the stale `âš ď¸Ź ASSUMPTION 62.30` on
  Plots Within Plots is now the user decision 2026-12-07.
- `src/core/hooks/promissory_pax.py` â€” only the Malevolency status clause (T-0203 committed): the
  public note reports the number of fleet-pool tokens really removed, so an empty pool reads
  "removed 0".
- `src/api/routers/space_cannon.py` â€” the panel's `targetShips` uses `space_cannon.offense_ships`,
  the same immunity-aware list as `combat_view`/`assign_hits`, so the UI's Auto assignment can no
  longer pick a protected ship (a 422).
- `src/core/space_cannon.py` â€” `cannon_immunity` / `offense_ships`: the Space Cannon Offense immunity
  is asked per ship type of the target, and the protected ships leave the target list, the hittable
  view (`combat_view`), the required hits and the assignable losses; `offense_targets` uses the
  filtered fleet on BOTH sides (the active player's own shots honour the target's immunity too),
  `fire_offense` and `reroll_pending` likewise.
- `src/core/technology.py` â€” new central `is_unit_upgrade(registry, technology_id)`.
- `src/core/objectives.py` â€” new read-only `secrets_scored(state, player_id)` (own secrets +
  `plot_scored`).
- `docs/rules_pax/F_firmament.md` â€” removed the seven fixed `## Implementation gaps` entries
  (Assail and Enervate stay, T-0201); the Seethe space-area bullet names its capacity condition with
  `tirules R_capacity.md#Rules Reference`; a new Myru Vos bullet records the per-ship-TYPE
  approximation.
- `docs/rules_pax/C_promissory_notes.md` â€” removed the Malevolency gap (section now says `None.`).
- `capture.py` needed no change: `_add`/`from_board` must keep accepting the capturer's own pieces
  (`return_own`, `produce_from_captured`), so the "own units stay" rule lives in the Seethe clause.
  `firmament.py`'s Malevolency note stays because the official (non-PAX) card uses that hook (T-0203
  replaces it in PAX only).
- Tests: `tests/test_pax_capture.py`, `tests/test_pax_gate_plots.py`,
  `tests/test_pax_mechs_breakthroughs.py`, `tests/factions/test_flows_firmament.py`,
  `tests/factions/test_firmament.py`, `tests/test_space_cannon.py` (panel API).

### QA

```
uv run pytest -q tests/test_pax_gate_plots.py tests/test_pax_capture.py \
  tests/test_pax_mechs_breakthroughs.py tests/factions/test_flows_firmament.py \
  tests/test_activity.py tests/test_tickets.py
222 passed in 17.58s

uv run pytest -q tests/test_space_cannon.py tests/test_reactions_tactical.py \
  tests/factions/test_argent.py tests/test_pax_promissory_notes.py \
  tests/factions/test_firmament.py tests/test_ruling_coverage.py \
  tests/test_objective_progress.py tests/test_objective_rulings.py \
  tests/test_objective_events.py tests/test_capture.py tests/test_capacity.py \
  tests/test_pax_gate_notes_relics_agendas.py tests/rulings_general
1807 passed in 32.22s

uv run pytest -q tests/test_pax_literal_guard.py     12 passed in 3.50s
uv run ruff check <14 touched files>                 All checks passed!
uv run mypy <14 touched files>                       Success: no issues found in 14 source files
```

Full-suite and engine runs were not attempted (parallel lanes own other files).

### Anti-vacuity

Every fix was reverted, its new test run, then restored:

| fix | test | reverted result |
| --- | --- | --- |
| Seethe never captures own units | `test_pax_capture.py::test_pax_seethe_reveal_never_captures_the_obsidians_own_units` | `assert 2 == 1` at `captured_tokens.get("infantry") == 1` |
| Seethe return optional | `test_pax_capture.py::test_pax_seethe_status_is_optional` (`decide=True`) | `assert not offers[0].mandatory` â†’ `assert not True` |
| Seethe ground force into space | `test_pax_seethe_returns_a_ground_force_into_a_space_area_with_room`, `test_pax_seethe_pairs_never_mix_a_kind_with_the_wrong_zone`, `test_flows_firmament.py::test_pax_seethe_returns_a_ground_force_into_a_space_area` | form: `ValueError: Invalid pair â€¦`; options: `assert '103|space' in {'103|buildp', '104|wellon'}`; API: `Invalid pair for: Captured mech to return and replace` |
| one field per captured type | `test_pax_seethe_pairs_never_mix_a_kind_with_the_wrong_zone` (shared `ground` key) | `assert 'ground' not in {'ships': â€¦, 'ground': â€¦}` |
| Extract excludes unit upgrades | `test_pax_gate_plots.py::test_extract_never_offers_a_unit_upgrade` | `assert ['gd', 'nm', 'dd2'] == ['gd', 'nm']` |
| The Sowing counts plot-scored secrets | `test_pax_mechs_breakthroughs.py::test_the_sowing_counts_a_secret_scored_through_plots_within_plots` + `test_flows_firmament.py::test_pax_sowing_counts_a_secret_scored_through_plots_within_plots` | `breakthrough_tg` 1 vs the expected 3 / API `assert 0 == 1` |
| Malevolency reveal with an empty pool | `tests/factions/test_firmament.py::test_malevolency_is_revealed_even_with_an_empty_fleet_pool` + `test_flows_firmament.py::test_pax_malevolency_is_revealed_with_an_empty_fleet_pool` | no reveal â†’ `assert notes` (flow) and `assert added` (unit test) |
| Malevolency empty pool note (official hook) | `tests/factions/test_firmament.py::test_malevolency_is_revealed_even_with_an_empty_fleet_pool` (note removed, condition kept) | `AssertionError: []` at the note check |
| Malevolency PAX note reports the real count | `test_flows_firmament.py::test_pax_malevolency_is_revealed_with_an_empty_fleet_pool` (old fixed sentence) | `assert 'removed 0' in 'revealed it and removed 1 fleet-pool token'` |
| Myru Vos per-ship immunity | `tests/factions/test_firmament.py::test_myru_vos_hides_only_the_moving_ships` (`return True`) | `assert not True` for the `destroyer` immunity |
| Myru Vos records the move | same test (recorder disabled) | `assert False` for the `cruiser` immunity |
| Myru Vos never whole-fleet | same test (`if not base_type: return bool(moved)` restored) | `assert not True` for a call without `base_type` |
| `offense_ships` filtering | same test (`offense_ships = target_ships`) | `{'cruiser': 1, 'destroyer': 1} == {'destroyer': 1}` |
| `combat_view` filtering | same test (filter removed) | `{'cruiser', 'destroyer'} == {'destroyer'}` |
| the active player's shots honour immunity | `test_space_cannon.py::test_active_player_cannot_target_a_fully_immune_fleet` (active branch on `target_ships`) | `assert ['p2'] == []` |
| the panel hides the immune ship | `test_space_cannon.py::test_api_panel_and_assign_honour_a_per_ship_immunity` (panel on `target_ships`) | `assert ['cruiser', 'destroyer'] == ['destroyer']` |

`registry`-through-the-helpers (item 8) and the docs-only edits are behaviour-preserving; every
seethe test above exercises them after the refactor.

### Open questions

- The Seethe reveal of all of a puppet's ground forces can let control settle to the Obsidian when
  its own coexisting units stand on the planet (the engine's generic control rule), which destroys
  the puppet's structures. No ruling covers that interaction; it is not exercised by the tests.


