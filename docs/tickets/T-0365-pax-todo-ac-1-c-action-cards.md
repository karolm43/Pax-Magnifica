---
id: T-0365
title: PAX rulings W3-AC-1: C_action_cards action-cards ... salvage get tests (38 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_action_cards.md`, headings `action-cards` ... `salvage`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 38 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-AC-1 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_action_cards/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_action_cards.md` and the card text in `assets/data/**`;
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

1. `tests/test_pax_action_cards.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_action_cards.py
uv run mypy tests/test_pax_action_cards.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount at start: 38 in-force `todo` points in `C_action_cards/` for headings
`action-cards`…`salvage` (tactical-bombardment is T-0366). 37 are now cited by a
body-checked `@pax_ruling` test in `tests/test_pax_action_cards.py` (one of them
`xfail(strict=True)`, finding F1), 1 is proposed `not-engine` below. No production
code was changed (anti-vacuity mutations in `reactions_agenda.py` /
`reactions_invasion.py` were reverted with the edit tool; `git diff` on both is empty).

| Point id | Test (`tests/test_pax_action_cards.py`) | New / existing | Notes |
|---|---|---|---|
| action-cards/1 | test_pax_bribery_runs_no_official_effect | new | Same setup/spend: official +1/TG, PAX +2/TG |
| action-cards/1 | test_pax_action_card_logic_is_registered_only_in_pax | existing (cited) | PAX effect registered, official effect differs, for every card |
| action-cards/2 | test_pax_deck_replaces_official_cards_in_place | new | PAX deck Counter == official deck Counter; each replaced id as often as official, no `bsp_` ids dealt |
| bribery/1 | test_pax_bribery_allows_zero_trade_goods | existing (cited) | Zero TG: playable, implemented, totals/TG unchanged |
| bribery/3 | test_pax_bribery_comes_before_outcome_changing_cards | new | Playable before; blocked after Hack Election and after CLT elected-player swap |
| bribery/4 | test_pax_bribery_tie_goes_to_the_speaker | new | Added votes tie 4-4 → TIEBREAK; non-speaker `decide_tie` refused, speaker decides |
| bribery/5 | test_pax_bribery_blocked_by_representative_government | new, **xfail(strict)** | See Finding F1 |
| confusing-legal-text/1 | test_pax_confusing_predictions_resolve_against_new_elected | new | Real reveal flow: two trade riders predicted p2; CLT swaps election p1→p2; both settle correct |
| confusing-legal-text/2 | test_pax_confusing_after_additional_votes_before_hidden_reveal | new | CLT playable after Bribery added votes, and while `covert_card` still hidden (step COUNTED) |
| construction-rider/1 | test_pax_construction_rider_then_another_rider | new | const_rider then trade_rider (different outcome) both played, both predictions stand |
| construction-rider/2 | test_pax_rider_resolves_after_the_agenda_effect | new | Law recorded + outcome resolved while riders pending (chooser=p1, no rewards yet); rewards land on `choose_rider` |
| construction-rider/3 | test_pax_construction_rider_by_a_player_who_cannot_vote | new | `block_voter(p1)` then const_rider playable + played |
| construction-rider/5 | test_pax_construction_rider_takes_a_structure_from_the_board | existing (cited) | Empty dock pool → dock taken from board planet dock1 |
| construction-rider/6 | test_pax_construction_rider_one_structure_within_placement_limits | new | Dock present → only PDS offered (dock refused); 2 PDS → only dock offered |
| construction-rider/7 | test_pax_construction_rider_saar_dock_needs_a_controlled_planet | new | Saar (`faction="saar"`): dock lands in the system's space area (`floating_structures.landing_zone`/`floating_in`), PDS on the controlled planet; nothing offered on p2's planet |
| direct-hit/1 | test_pax_direct_hit_for_each_sustained_unit_in_combat | new | Two DH copies destroy two sustained dreadnoughts (5→3), second copy playable after first |
| direct-hit/2 | test_pax_direct_hit_for_each_sustained_unit_in_combat | new | In-combat half |
| direct-hit/2 | test_direct_hit_destroys_a_ground_force_that_sustained_against_space_cannon | existing (cited) | Outside-combat (Space Cannon Defense) half |
| direct-hit/3 | test_pax_direct_hit_outside_combat_enforces_capacity_at_once | new | Sustained carrier destroyed outside combat: carrier + 4 fighters gone at once, no capacity window/offers |
| direct-hit/4 | test_pax_sustain_decision_waits_for_direct_hit | new | Assign turn sits with DH holder (p1); p2's `assign_combat_hits` refused while window open; DH destroys |
| direct-hit/5 | test_direct_hit_destroys_a_ground_force_that_sustained_against_space_cannon | existing (cited) | Mech sustained vs Space Cannon is destroyed in PAX |
| direct-hit/5 | test_official_direct_hit_cannot_target_a_ground_force | existing (cited) | Same state: official card cannot target the mech, PAX can |
| ghost-squad/1 | test_pax_ghost_squad_after_commit_assignment | new | Real invasion: not playable before `commit_ground_forces`, playable after |
| ghost-squad/2 | test_pax_ghost_squad_answers_component_commit_not_placement | new | Yin-hero `start_component_invasion` opens window; placement without invasion does not |
| ghost-squad/3 | test_pax_ghost_squad_may_move_zero_ground_forces | new | `units=[]` plays; PAX infantry placed, nothing moved |
| ghost-squad/4 | test_pax_ghost_squad_ul_cannot_move_a_hel_titan | new | Ul pds never offered in ghost inputs; moving it raises ValueError |
| ghost-squad/5 | test_pax_ghost_squad_chooses_among_landed_planets | new | `infantry_planet` form offers both landed planets; choosing pl2 places there; pl3 refused |
| ghost-squad/6 | — | **proposed `not-engine`** | See below |
| ghost-squad/7 | test_ghost_squad_pax_needs_no_second_planet | existing (cited) | Playable with only the landed-on planet controlled |
| ghost-squad/8 | test_ghost_squad_moves_from_several_planets | existing (cited) | Forces move from pl1+pl2 to pl3 |
| hack-election/1 | test_pax_hack_election_two_other_voters | new | Form offers only other voters (not self, not a non-voter); self refused; <2 other voters → unplayable |
| hack-election/2 | test_pax_hack_election_switches_counts_only | new | Counts swapped, outcomes kept, totals recomputed, pending outcome follows |
| hack-election/3 | test_pax_hack_election_not_blocked_by_representative_government | new | Under PAX rep_govt "for": hack playable and swaps 5↔1 |
| hack-election/4 | test_hack_election_may_follow_another_outcome_change | existing (cited) | Hack after CLT legal |
| overrule/1 | test_pax_overrule_vp_lead_boundary | new | Exactly +2 playable; +1 not playable and play raises |
| overrule/2 | test_pax_overrule_any_strategy_card | new | All 8 initiatives offered; own exhausted card 1 and p2's chosen card 2 both play |
| overrule/3 | test_pax_overrule_primary_no_secondary_no_exhaust | new | `no_secondary=True`, `secondary_players=None`, no offers to others, card stays readied, action card consumed; the Leadership primary (initiative 1) gains 3 tokens (8→11) |
| salvage/1 | test_pax_salvage_captures_only_this_steps_losses | new | Fighter destroyed this step captured; standing destroyer not captured |
| salvage/2 | test_pax_salvage_captures_only_this_steps_losses | new | Fighter → captured token; space combat kind (GF never present) |
| salvage/3 | test_pax_salvage_captures_only_this_steps_losses | new | Fighter → 0 TG; destroyer → captured unit + 1 TG |
| salvage/4 | test_pax_salvage_with_nothing_to_capture | new | Zero pending hits: playable, played, captured empty, TG unchanged, destroyer stands |

Changed files: `tests/test_pax_action_cards.py` (28 new tests, 8 `@pax_ruling`
citations added to existing tests), this ticket. `tests/pax_rulings_status.json`
deliberately untouched: delete the 37 cited `todo` entries above (bribery/5's
entry may go too — its xfail test carries the citation), and set ghost-squad/6
to `not-engine` with the reason below.

### Findings

- **F1 (bribery/5, xfailing).** PAX Representative Government "For" does not block
  PAX Bribery. The law gates planet-count votes (`votes_by_planet_count`, asserted
  true in the test), but `_no_additional_votes` in
  `src/core/hooks/reactions_agenda.py` only checks `agenda_phase.single_vote`
  (the official law's permit), which the PAX law does not register. Bribery is
  playable and adds votes under the PAX law. Suggested fix for a follow-up ticket:
  `_no_additional_votes` should also return `agenda_phase.votes_by_planet_count(...)`
  (official Bribery/Distinguished are unaffected: that permit is PAX-only).
  The new test is `xfail(strict=True)` with this reason.
- **F2 (bribery/3 nuance, informational).** After a rank-only Confusing Legal Text
  (no elected-player swap) Bribery stays playable, because only the elected swap
  stamps `OUTCOME_CHANGED`. The point's rationale ("before any effect that changes
  the outcome") covers the tested clauses (Hack Election, CLT elected swap); the
  rank-only order is not asserted either way.

### not-engine proposals

- `C_action_cards/ghost-squad/6` → `not-engine`: "with no infantry left in the
  reinforcements nothing is placed". Infantry reinforcements are unlimited tokens
  in the engine (`production.reinforcements_left` returns `None` for
  fighter/infantry, `src/core/production.py:668`), so `needs_board_source` can
  never be true for the infantry the card places; the clause has no reachable
  engine state. (The guard branch in `ghost_squad_pax` is dead for infantry.)

### Anti-vacuity

No production change ships in this ticket (coverage tests for existing behaviour,
plus one xfail that fails today). Representative mutations, each applied with the
edit tool, run, then reverted exactly (`git diff` on both hook files empty after):

- `hack_pax`: commented out `agenda_phase.swap_votes(...)` →
  `test_pax_hack_election_switches_counts_only` FAILED:
  `assert ('p2', 5) == ('p2', 1)`; restored → green.
- `ghost_squad_pax`: `count = 0` instead of reading "Place 1 infantry" →
  `test_pax_ghost_squad_chooses_among_landed_planets` and
  `test_pax_ghost_squad_may_move_zero_ground_forces` FAILED
  (`assert {} == {'infantry': 1}`); restored → green.
- `bribery_pax`: `_PAX_BRIBERY_VOTES_PER_TG = 1` →
  `test_pax_bribery_runs_no_official_effect` FAILED (totals `{'for': 4, ...}` vs
  expected 6); restored → green.
- bribery/5 needs no mutation: it xfails because the behaviour is absent today
  (`1 xfailed` in every run); it turns XPASS(strict) red the day F1 is fixed.

### QA

- `uv run pytest -q tests/test_pax_action_cards.py tests/test_pax_ruling_coverage.py`
  → **90 passed, 1 xfailed** (the coverage guard is green before the orchestrator's
  status edit, as expected: cited points may also keep a status entry).
- `uv run ruff check tests/test_pax_action_cards.py` → clean.
- `uv run mypy tests/test_pax_action_cards.py` → clean.
- Skipped: full suite (out of scope; T-0353 has the tree dirty in parallel).
  Frontend QA N/A.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed (tests + ticket only, still no production change):

- **SHOULD_FIX construction-rider/7**: `test_pax_construction_rider_saar_dock_needs_a_controlled_planet`
  now uses `faction="saar"` (the attempt-1 draft wrongly used `"titans"`/Ul).
  It asserts `floating_structures.floats(...)` and
  `landing_zone(...) == "space"`, resolves the rider reward, and asserts the dock
  is in `space_units` / `floating_in(...) == {"spacedock": 1}` and NOT on the
  planet; the PDS half now also resolves and lands on the controlled planet.
  No structure is offered on p2's planet in the same system (kept).
- **ghost-squad/8 NIT**: `test_ghost_squad_moves_from_several_planets` gained the
  negative case - moving infantry from pl2 back to pl2 raises
  `ValueError("Move to a different planet you control.")`.
- **overrule/3 NIT**: the test now asserts `took_action_this_turn is True` after
  the play (the card counts as the player's action), in addition to hand removal.
- **ghost-squad/2 NIT**: part (b) now genuinely exercises placement without
  commitment via `unit_ops.place_units(..., UnitCause.PLACED)` (no invasion, no
  window, card unplayable); docstring reworded to say placement, not commitment.
- **Ticket note corrected**: overrule/3 row now reads "the Leadership primary
  (initiative 1) gains 3 tokens (8→11)" instead of "primary pays 3 tokens";
  construction-rider/7 row updated to the Saar/space-area behaviour.

Anti-vacuity (attempt 2, edit-tool mutations, reverted exactly; `git diff` on
both files empty afterwards):

- `floating_structures.landing_zone` made to always return the planet zone →
  saar test FAILED (`- space + accoen` at the `landing_zone` assert); restored → green.
- ghost destination check removed in `reactions_invasion.py` →
  `test_ghost_squad_moves_from_several_planets` FAILED
  (`Failed: DID NOT RAISE ValueError`); restored → green.

QA (attempt 2): `uv run pytest -q tests/test_pax_action_cards.py
tests/test_pax_ruling_coverage.py` → **90 passed, 1 xfailed**;
`uv run ruff check tests/test_pax_action_cards.py` → clean;
`uv run mypy tests/test_pax_action_cards.py` → clean.
