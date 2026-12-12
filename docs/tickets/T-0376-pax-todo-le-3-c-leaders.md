---
id: T-0376
title: PAX rulings W3-LE-3: C_leaders mathis-mathinus ... trrakan-aun-zulok get tests (15 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_leaders.md`, headings `mathis-mathinus` ... `trrakan-aun-zulok` (incl. the Sh'val points after T-0356), that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 15 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-LE-3 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_leaders/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_leaders.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: T-0356.

## Steps

1. `tests/test_pax_gate_leaders.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_gate_leaders.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_gate_leaders.py
uv run mypy tests/test_pax_gate_leaders.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Changed files: `tests/test_pax_gate_leaders.py` (imports extended; a new T-0376 section with 15
`@pax_ruling` tests through the real core path on `variants.PAX`), this ticket. No production code
changed (`pax_rulings_status.json` untouched - the table below is for the orchestrator's edit).
Recount at start: exactly the 15 `todo` points listed below (`mathis-mathinus` 3, `t-ro` 5,
`sh-val-harbinger` 1/2/3/5 - 4 and 6 were already `covered-by-flow`, 7 already marked -
`trrakan-aun-zulok` 1/2/4 - 3 already marked).

QA (all run in this session):

- `uv run pytest -q tests/test_pax_gate_leaders.py tests/test_pax_ruling_coverage.py` -
  **36 passed, 1 xfailed**. The guard is green with the status entries still in place; verified via
  `marked_ids()` that all 15 ids below are cited from `tests/test_pax_gate_leaders.py`.
- `uv run ruff check tests/test_pax_gate_leaders.py` - no issues.
- `uv run mypy tests/test_pax_gate_leaders.py` - no issues.

### Anti-vacuity

Four production hooks were temporarily mutated (edit tool only, restored exactly; `git diff` on
`winnu.py`/`sardakk.py`/`argent.py` is clean afterwards), each targeted test failed, then passed:

- `test_pax_mathis_offered_after_secondary_performs_primary_alone`: `_mathis_pax_ready` ability
  `"secondary"` -> `"primary"` (`winnu.py`) -> `assert not any(o.label.startswith("Mathis") ...)`
  FAILED (a primary offered it); restored -> passed.
- `test_pax_tro_remove_token_with_no_fleet_tokens_removes_no_infantry`: `_pax_remove_count`
  (`sardakk.py`) `pool_count(...) -> pool_count(...) + 1` -> the zero-fleet case produced a
  `remove` pick row, `assert not any(row["key"] == "remove" ...)` FAILED; restored -> passed.
- `test_pax_shval_skips_space_cannon_space_combat_and_bombardment`: `pax_hero_skips_bombardment`
  (`sardakk.py`) `return True -> False` -> `assert rules_hooks.permits(POINT_INVASION_SKIP_BOMBARDMENT, ...)`
  FAILED (`assert False`); restored -> passed.
- `test_pax_trrakan_extra_die_only_for_unit_ability_rolls`: `_one_more_die` (`argent.py`)
  `return 1 -> 0` -> `assert rules_hooks.modify(point, ...) == 1` FAILED (`assert 0 == 1`,
  `space_cannon.extra_dice`); restored -> passed.

### Point table (id -> test; all in tests/test_pax_gate_leaders.py, all new)

| Point | Test | Notes |
|---|---|---|
| mathis-mathinus/1 | test_pax_mathis_offered_after_secondary_performs_primary_alone | Secondary fire offers it, primary does not; accepting purges, `pending_strategy.initiative == 1`, `secondary_players == []`, no STRATEGY_SECONDARY window |
| mathis-mathinus/2 | test_pax_mathis_has_no_component_action_button | Playability row and form are `passive`/`playable is False`; playing it as a component action raises |
| mathis-mathinus/3 | test_pax_mathis_primary_is_not_a_strategic_action_for_acquiescence | After the PAX hero primary, `acquiescence_window == []` and the note condition refuses; positive control: a normal secondary window offers it |
| t-ro/1 | test_pax_tro_places_two_infantry_for_any_active_player | Sardakk-active push and other-active cooperative pull (`boosts.request`); decider is the active player, planet +2, agent exhausted |
| t-ro/2 | test_pax_tro_remove_token_only_instead_of_placing | "none" keeps token+infantry; short removal raises `exactly 2 infantry`; exact fleet count removes token; placing exhausts the single decision |
| t-ro/3 | test_pax_tro_remove_token_with_no_fleet_tokens_removes_no_infantry | Fleet 0: no `remove` pick row, label says "Remove 0 infantry", token removed, all infantry stay |
| t-ro/4 | test_pax_tro_removed_infantry_may_come_from_space_and_planets | Chips offered from space and planet; removing 1+1 empties both zones as picked, token removed |
| t-ro/5 | test_pax_tro_placed_infantry_taken_from_the_board | **xfail(strict=True)** - see Findings |
| sh-val-harbinger/1 | test_pax_shval_skips_space_cannon_space_combat_and_bombardment | Step jumps MOVEMENT -> INVASION, no combat, skip-bombardment permit fires, `begin_invasion` enters COMMIT never BOMBARDMENT |
| sh-val-harbinger/2 | test_pax_shval_ships_return_not_destroyed_and_move_offers_dropped | Carrier back in reinforcements (+1 reserve), `capture.on_destroyed` spy never fires, a pending SHIPS_MOVED offer is dropped, no UNIT_DESTROYED offer |
| sh-val-harbinger/3 | test_pax_shval_parley_puts_committed_forces_in_space_over_capacity | PAX hero -> hits assigned -> commit 2 infantry -> Parley returns them to space (2 infantry, no carrier) -> `players_with_excess == ["p1"]` |
| sh-val-harbinger/5 | test_pax_shval_blocks_other_players_action_cards | `action_cards.forbidden_reason` fires for p2 after the hero, empty for the owner p1 (before: empty for both) |
| trrakan-aun-zulok/1 | test_pax_trrakan_blitz_counts_battlestation_dock_does_not | `_ability_units` 3; a dock with a deferred Experimental Battlestation shot still counts 3 (unlock false); Blitz effect -> 6 and `refresh_unlocks` unlocks, on the PAX registry |
| trrakan-aun-zulok/2 | test_pax_trrakan_extra_die_only_for_unit_ability_rolls | MODIFY +1 on space-cannon / bombardment / AFB points, 0 on the combat point; a real AFB roll shows `extraDice == 1`, 5 dice for 2 destroyers |
| trrakan-aun-zulok/4 | test_pax_trrakan_remote_needs_adjacency_and_a_map | Adjacent token system: remote AFB units exist and both remote permits fire; far system ("201"): none; `grid=None`: both permits False |

### Findings

- **`t-ro/5` [B] premise vs unlimited infantry tokens (xfail, director ruling needed).** The point
  says placed infantry not in reinforcements are taken from the board. The engine's infantry
  supply is unlimited substitute tokens (`production.reinforcements_left` returns `None` for
  infantry, `src/core/board_reinforcements.py` docstring), so there is no "none left" state for
  infantry anywhere in the engine (every placement shares this) and `tro_place_pax` simply places
  the 2 infantry; no board unit is taken. I did not change `sardakk.py`: the central token rule is
  deliberate and engine-wide, and whether the [B] point should be reworded to match it (or infantry
  plastic capped) is a director decision, not a local hook fix. `test_pax_tro_placed_infantry_taken_from_the_board`
  is `xfail(strict=True)` asserting the board-take behaviour. The orchestrator should NOT delete
  the `t-ro/5` todo entry until the director rules; the other 14 entries can go.

No `not-engine` or `covered-by-flow` proposals: every other point had a core path and is cited
above. Skipped checks: none of the ticket's QA commands; broader suites (full backend) not run per
the ticket's targeted QA list.
