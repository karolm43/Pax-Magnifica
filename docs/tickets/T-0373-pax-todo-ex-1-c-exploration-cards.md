---
id: T-0373
title: PAX rulings W3-EX-1: C_exploration_cards all headings get tests (16 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_exploration_cards.md`, headings all headings, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 16 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-EX-1 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_exploration_cards/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_exploration_cards.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: -.

## Steps

1. `+tests/test_pax_exploration.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_exploration.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_exploration.py
uv run mypy tests/test_pax_exploration.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount at start: exactly the 16 `todo` points of the slice were still in
`tests/pax_rulings_status.json` (2 general + 3 Abandoned Warehouses + 6 Demilitarized Zone +
5 Freelancers). Several clauses already had official-set tests (e.g. Peace Accords on a DMZ
planet, Freelancers not placing on a still-queued planet, the PAX DMZ space-area option);
those were body-checked but, per the ticket, an official-set proof alone is not enough for a
PAX point, so every point got a new test on the PAX content set (`variants.PAX`) through the
real `core.exploration` / `core.production` paths. No production code was changed (final tree:
only the test file and this ticket); no `covered-by-flow` or `not-engine` proposals were needed.

### Points proved (new tests, all in `tests/test_pax_exploration.py`)

| point id | test | new/existing | notes |
|---|---|---|---|
| `C_exploration_cards/exploration-cards/1` | `test_replaced_cards_resolve_with_pax_text_only` | new | all aw1-aw4 (PAX options/TG, no official `gain`/`skip`), frln1-frln3 (`cost_delta == -1.0`), dmz (structure travels to another planet); asserts `variant_replaced == black_spectrum` and the PAX card texts |
| `C_exploration_cards/exploration-cards/2` | `test_instant_card_goes_to_discard_even_when_it_changes_nothing` | new | Freelancers declined (no grant) and Warehouses at the commodity cap both end in the deck discard with fate `discarded` |
| `C_exploration_cards/abandoned-warehouses/1` | `test_warehouse_gain_stops_at_the_commodity_value` | new | 2 industrial planets, value 3 / holding 2 -> stops at 3 |
| `C_exploration_cards/abandoned-warehouses/2` | `test_warehouse_trade_good_and_conversion_come_before_the_industrial_gain` | new | at cap: plain resolve -> (2 commodities, 1 TG); convert -> (2, 2), i.e. industrial-first would end at 1 commodity |
| `C_exploration_cards/abandoned-warehouses/3` | `test_warehouse_counts_the_industrial_trait_from_planet_or_attachment` | new | bare tiamat counts 1 (hercalor only); + Terraform attachment (`planet_traits` gains industrial) counts 2; p2's industrial planet excluded |
| `C_exploration_cards/demilitarized-zone/1` | `test_peace_accords_may_take_a_demilitarized_planet` | new | PAX registry rerun of the official ruling test: `peace_targets` includes the DMZ planet, `peace_accords` gains it, attachment stays |
| `C_exploration_cards/demilitarized-zone/2` | `test_ground_forces_cannot_be_committed_to_a_demilitarized_planet` | new | `deploy_planets` excludes the DMZ planet (contrast without it) and `commit_ground_forces` raises |
| `C_exploration_cards/demilitarized-zone/3` | `test_dmz_removes_every_players_units_keeping_their_owner` | new | p1 infantry/pds and p2 infantry/mech all leave tiamat and land on hercalor under their own owners |
| `C_exploration_cards/demilitarized-zone/4` | `test_dmz_destination_is_a_controlled_non_dmz_planet_not_a_station` | new | destinations == {hercalor} only: excludes the explored planet, a DMZ planet (lazulrex), a space station (loststation) and p2's planet; DMZ param rejected |
| `C_exploration_cards/demilitarized-zone/5` | `test_dmz_ground_forces_may_always_go_to_space` | new | with another planet available `attach_space` works; with none it is the only option with no params and the infantry reaches the carrier in space |
| `C_exploration_cards/demilitarized-zone/6` | `test_dmz_structure_without_a_destination_returns_to_reinforcements` | new | no pds of either owner left anywhere on the board/in space; `reinforcements_left(pds)` back to the cap 6 for both owners |
| `C_exploration_cards/freelancers/1` | `test_freelancers_cannot_place_on_a_planet_still_waiting_for_exploration` | new | PAX rerun: `allowed_ground_zones` has the explored planet, not the queued hercalor |
| `C_exploration_cards/freelancers/2` | `test_freelancers_with_empty_reinforcements_takes_a_unit_from_the_board` | new | all 4 mechs deployed (damaged) on wellon: no-source produce raises, board-source produce places 1 undamaged mech on tiamat, far system drops to 3; a token system is rejected as a source |
| `C_exploration_cards/freelancers/3` | `test_freelancers_produces_in_the_explored_system_even_off_turn` | new | active player/system elsewhere: grant is `free` at the explored system, cruiser produced there |
| `C_exploration_cards/freelancers/4` | `test_freelancers_discount_applies_to_the_one_unit_and_floors_at_zero` | new | `units == 1`, `cost_delta == -1.0`; infantry 1->0.0, cruiser 2->1.0, carrier 3->2.0; producing 2 units raises the limit error |
| `C_exploration_cards/freelancers/5` | `test_freelancers_may_spend_influence_as_resources` | new | tiamat (1 res / 2 inf): `pay_value == 2`; a carrier (2 after discount) is paid by exhausting tiamat alone, 0 TG spent |

For the orchestrator: delete the 16 `todo` entries above from `tests/pax_rulings_status.json`
(the file was not edited here, per instructions).

### Findings

None. No point failed on the PAX content set, so no `xfail` tests and no code fix were needed.

### Anti-vacuity

No production change ships with this ticket (tests only), so the new tests were mutation-checked
against `src/core/exploration.py` (each mutation applied with the edit tool, run, then put back;
final `git diff -- src/core/exploration.py` is empty):

1. `cost_delta=-1.0` -> `0.0` in `_apply_freelancers_pax`:
   `test_freelancers_discount_applies_to_the_one_unit_and_floors_at_zero` and
   `test_replaced_cards_resolve_with_pax_text_only` FAILED
   (`assert grant.cost_delta == -1.0` got `0.0`, line 147). Restored.
2. Conversion call in `_apply_warehouses_pax` disabled:
   `test_warehouse_trade_good_and_conversion_come_before_the_industrial_gain` FAILED
   (`assert (2, 2) == (2, 2)` got `(2, 1)` at line 225). Restored.
3. `is_demilitarized` filter removed from `_pax_dmz_destinations`:
   `test_dmz_destination_is_a_controlled_non_dmz_planet_not_a_station` FAILED
   (`destinations == {'hercalor'}` got extra `'lazulrex'`, line 337). Restored.

Green again after restore: `21 passed` (16 new tests + 5 guard tests).

### QA

- `uv run pytest -q tests/test_pax_exploration.py tests/test_pax_ruling_coverage.py` -> `21 passed`
- `uv run ruff check tests/test_pax_exploration.py` -> no issues
- `uv run mypy tests/test_pax_exploration.py` -> no issues

Changed files: `tests/test_pax_exploration.py` (new), `docs/tickets/T-0373-pax-todo-ex-1-c-exploration-cards.md`.
No skipped checks. No open questions.
