---
id: T-0385
title: PAX rulings W3-RE-3: C_relics the-codex ... the-syncretone get tests (25 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_relics.md`, headings `the-codex` ... `the-syncretone`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 25 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-RE-3 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_relics/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_relics.md` and the card text in `assets/data/**`;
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

1. `tests/test_pax_relic_immunity.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_relic_immunity.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_relic_immunity.py
uv run mypy tests/test_pax_relic_immunity.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount (via `tests/test_pax_ruling_coverage.parse_corpus` + `tests/pax_rulings_status.json`):
exactly the 25 `todo` points of `the-codex` ... `the-syncretone`, none cited before. All 25 are
now cited by new body-checked tests in `tests/test_pax_relic_immunity.py` (PAX content set,
real core paths). No `covered-by-flow` / `not-engine` proposals and no `xfail` findings: every
clause proved. `tests/pax_rulings_status.json` was NOT edited by this ticket (its current
uncommitted diff belongs to parallel work); the orchestrator deletes the 25 `todo` entries below
at commit time — after which the guard stays green (it already passes with the citations).

| point id | test (`tests.test_pax_relic_immunity::`) | new/existing | notes |
|---|---|---|---|
| C_relics/the-codex/1 | test_codex_empty_deck_is_reshuffled_from_the_discard_at_once | new | empty deck -> discard is the new deck (inputs see none; effect reshuffles then finds nothing to take); non-empty deck untouched |
| C_relics/the-codex/2 | test_codex_discard_pile_is_public_to_every_player | new | p2 gets the identical discard options as p1 |
| C_relics/the-codex/3 | test_codex_end_of_turn_draws_only_as_many_as_discarded | new | 2-card hand: max 2, discards 2, draws deck[:2] |
| C_relics/the-codex/4 | test_codex_end_of_turn_draw_after_discard_can_return_a_discarded_card | new | seed search (200 seeds, deterministic): just-discarded card drawn back after reshuffle |
| C_relics/the-crown-of-emphidia/1 | test_emphidia_offers_only_trait_planets | new | mixed system found via registry data; only the traited planet offered, plain one refused |
| C_relics/the-crown-of-emphidia/2 | test_emphidia_explore_is_offered_after_every_tactical_action | new | accepted explore leaves relic ready; second tactical END offers again |
| C_relics/the-crown-of-emphidia/3 | test_emphidia_offered_when_the_tactical_action_ends_in_retreat_or_loss | new | through `tactical.end_tactical_action` (see fix below) |
| C_relics/the-crown-of-emphidia/4 | test_emphidia_tomb_purge_is_at_the_start_of_the_status_phase | new | START offers/pays, END does not |
| C_relics/the-crown-of-emphidia/5 | test_emphidia_own_explore_can_produce_the_tomb_and_the_purge_same_round | new | cultural deck forced to `toe`; explore attaches it, START-status purge pays in the same round |
| C_relics/the-crown-of-thalnos/1 | test_thalnos_dice_are_capped_by_ship_capacity_only | new | max == ship capacity with dock+Plenary on a planet; capacity unchanged without them; over-max refused |
| C_relics/the-crown-of-thalnos/2 | test_thalnos_is_offered_in_space_combat_only | new | space combat offers; ground combat (same fleets) does not |
| C_relics/the-crown-of-thalnos/3 | test_thalnos_hits_may_be_assigned_to_the_tyrant | new | Crown backfire hits: `card_hits == 0`, required_hits 2, Tyrant sustains+is destroyed normally |
| C_relics/the-crown-of-thalnos/4 | test_thalnos_backfire_hits_can_be_cancelled_by_shields_holding | new | 1-4 dice: opponent-produced hits pending on owner; Shields Holding (`sh1` via `play_action_card`) cancels both |
| C_relics/the-obsidian/1 | test_neuraloop_purging_the_obsidian_trims_one_unscored_secret | new | mixed 2 scored + 2 unscored -> trims 1 unscored; all 4 scored -> no discard, VP untouched |
| C_relics/the-obsidian/2 | test_obsidian_leaving_play_by_any_effect_trims_unscored_only | new | purge path trims unscored only (scored choice refused); all-scored transfer (Siphon-shaped) discards nothing |
| C_relics/the-obsidian/3 | test_siphon_moving_the_obsidian_draws_a_secret_for_the_taker | new | Siphon plot: taker gains the card and draws the seeded secret |
| C_relics/the-prophet-s-tears/1 | test_prophets_tears_cannot_be_used_on_a_direct_gain | new | `grant_technology`: no exhaust, no draw, no offer |
| C_relics/the-prophet-s-tears/2 | test_prophets_tears_draws_when_a_faction_ability_replaces_research | new | Nekro + RESEARCH_REPLACED event -> exhaust + draw 1 |
| C_relics/the-prophet-s-tears/3 | test_prophets_tears_action_purges_before_researching_normally | new | pair from the real inputs; missing-prereq tech refused; purged (not exhausted), no draw, relic skip gone |
| C_relics/the-prophet-s-tears/4 | test_prophets_tears_override_applies_to_the_action_only_not_normal_research | new | normal Nekro research replaced (not gained); ACTION pair both gained |
| C_relics/the-syncretone/1 | test_syncretone_is_no_planet_for_election_and_never_a_payment | new | not in `candidate_outcomes("planet")`; in vote values but `spendable_only == {}` and absent from payment values |
| C_relics/the-syncretone/2 | test_syncretone_vote_spends_it_at_player_count_and_readies_in_status | new | 3 players -> influence/votes 3, exhausted by the vote; `ready_all_relics` (status step) readies it |
| C_relics/the-syncretone/3 | test_syncretone_overrides_vote_prevention | new | `block_voter_for_phase` leaves owner unblocked (and blocks a card-less control) |
| C_relics/the-syncretone/4 | test_syncretone_purge_lets_ships_pass_and_enter_foreign_systems | new | before purge route blocked, after purge `can_move` through + `move_fleet` into the enemy system, `start_combat` there |
| C_relics/the-syncretone/5 | test_syncretone_purge_does_not_ignore_anomalies | new | supernova intermediate still blocks after the purge |

### Production fix (local, component hook only)

`src/core/hooks/relics_events.py` (PAX Emphidia): `tactical.end_tactical_action` clears
`active_system` before firing `TACTICAL_ACTION/END`, so `_pax_emphidia_planets` (reading
`state.active_system`) made the PAX explore unreachable in a real game — the empty candidate
list also suppressed the offer. The hook now reads the active system from the event ctx
(`position`) in the condition, the inputs and the effect (falling back to `state.active_system`
for manual fires). Rule text is unambiguous; no other production file touched, none of T-0353's
files and not `src/engine/legal.py`.

### Anti-vacuity

For the production fix the hunk was temporarily reverted by editing only
`src/core/hooks/relics_events.py` (condition back to ignoring the ctx position), the new test
run red, then restored and run green:

- `test_emphidia_offered_when_the_tactical_action_ends_in_retreat_or_loss` FAILED with the fix
  reverted (`assert False` — no Crown of Emphidia offer after `end_tactical_action`); restored -> passed.

The other 24 points are new tests over pre-existing implementations (no production hunk to
revert); each asserts concrete values on the real path above (counts, owners, VP, exhausted
lists), not the presence of the citation.

### QA

- `uv run pytest -q tests/test_pax_relic_immunity.py tests/test_pax_ruling_coverage.py` -> **66 passed**
- `uv run ruff check tests/test_pax_relic_immunity.py src/core/hooks/relics_events.py` -> no issues
- `uv run mypy tests/test_pax_relic_immunity.py src/core/hooks/relics_events.py` -> success, no issues
- Neighbour regression for the fix: `uv run pytest -q tests/test_pax_relics_a.py -k emphidia tests/test_relics.py -k "emphidia or tomb"` -> **6 passed**
- Skipped: full suite / frontend (out of scope for this ticket).

### Findings

None. No `not-engine` proposals (every point has an engine path and is now cited); orchestrator:
delete the 25 `todo` entries listed in the table from `tests/pax_rulings_status.json` at commit.
