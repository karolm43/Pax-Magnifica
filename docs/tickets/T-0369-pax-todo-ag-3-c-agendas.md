---
id: T-0369
title: PAX rulings W3-AG-3: C_agendas enforced-travel-ban ... minister-of-commerce get tests (39 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_agendas.md`, headings `enforced-travel-ban` ... `minister-of-commerce` (incl. the Minister of Policy points of T-0354/T-0355), that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 39 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-AG-3 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_agendas/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_agendas.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: T-0355 (same test file).

## Steps

1. `tests/test_pax_agendas_2.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_2.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_agendas_2.py
uv run mypy tests/test_pax_agendas_2.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Scope recount (2026-12-12, after T-0355): 41 `todo` points in the range
`enforced-travel-ban` ... `minister-of-commerce`, plus `minister-of-policy/1`
(`/2` was already marked by T-0355). 36 are proven by new `@pax_ruling` tests in
`tests/test_pax_agendas_2.py` (one existing test in that file newly decorated),
4 are proposed `covered-by-flow` below, 1 is proposed `not-engine`. No production
code was changed and no `xfail` was needed; `tests/pax_rulings_status.json` was
not edited (the deletions now visible there are other builders' ranges).

| point id | test (`tests/test_pax_agendas_2.py` unless noted) | new/existing | notes |
|---|---|---|---|
| C_agendas/enforced-travel-ban/1 | test_travel_ban_does_not_affect_the_creuss_player | new | route + hook on the PAX set; Creuss sails, others blocked |
| C_agendas/enforced-travel-ban/2 | test_travel_ban_blocks_only_normal_wormhole_adjacency | new | Lost Star Chart adjacency still works; PAX Reconstruction swap stays blocked (user 2026-12-08) |
| C_agendas/enforced-travel-ban/3 | test_travel_ban_blocks_a_retreat_through_wormholes | new | retreat destinations exclude the wormhole under the law |
| C_agendas/enforced-travel-ban/4 | test_travel_ban_keeps_space_cannon_and_neighbours_through_wormholes | new | deep-space PDS remote shooter + neighbours through wormholes |
| C_agendas/enforced-travel-ban/5 | tests.test_pax_agendas_3::test_travel_ban_token_lets_the_active_player_ignore_the_law_for_a_turn | existing, covered-by-flow proposal | body-checked: spend at any time, active player ignores, others still blocked, TURN marker |
| C_agendas/executive-sanctions/1 | test_executive_sanctions_do_not_affect_the_yssaril_player | new | Yssaril limit None; holder 5, others 3 |
| C_agendas/executive-sanctions/2 | test_executive_sanctions_neural_motivator_stacks_on_the_new_baseline | new | holder+NM 7, other+NM 5, plain 3 |
| C_agendas/fleet-regulations/1 | test_fleet_regulations_trim_tokens_back_to_reinforcements_and_ships | new | holder cap 5: excess token to reinforcements (other pools unchanged), excess ships open FLEET_POOL window |
| C_agendas/fleet-regulations/2 | test_fleet_regulations_do_not_stop_letnev_armada | new | non-holder cap 4, Armada pool 6, no excess |
| C_agendas/fleet-regulations/3 | test_fleet_regulations_mahact_edict_at_the_limit_returns_a_token | new | Edict adds 5th token over cap, Fleet Regulations offer returns it to owner's reinforcements |
| C_agendas/galactic-crisis-pact/1 | test_crisis_leadership_secondary_immediately_in_the_agenda_phase | new | influence spent, token from reinforcements, no strategy token paid |
| C_agendas/galactic-crisis-pact/2 | (same test) | new | phase AGENDA, STRATEGY_SECONDARY window, speaker-order queue |
| C_agendas/galactic-crisis-pact/3 | test_crisis_secondaries_still_pay_their_costs_and_planets_ready | new | Leadership planet paid + readied at agenda end; Technology 4 resources paid; Warfare grant `free is False` |
| C_agendas/galactic-crisis-pact/4 | test_crisis_technology_specialty_skip_and_planet_readies | new | specialty exhaust ignores prereq in crisis Technology; planet readies |
| C_agendas/galactic-crisis-pact/5 | test_crisis_aida_skip_on_a_unit_upgrade_does_not_ready | new | AIDA exhaust on unit upgrade; AIDA stays exhausted after agenda end |
| C_agendas/galactic-crisis-pact/6 | test_crisis_card_held_by_political_stability_is_electable | new | PS-held Leadership ("1") is among the outcomes |
| C_agendas/galactic-crisis-pact/7 | test_crisis_top_voter_who_follows_gets_no_primary | existing, newly decorated | following the free secondary leaves no primary offer and no pending strategy |
| C_agendas/homeland-defense-act/1 | tests.test_pax_agendas_4::test_homeland_defense_top_for_places_a_pds | existing, covered-by-flow proposal | asserts 2 PDS: top voter placement + the law's own extra on it |
| C_agendas/homeland-defense-act/2 | test_homeland_defense_extra_pds_on_a_placement_of_two | new | one additional-PDS offer (zone = that planet) on a placement of 2; PAX does not lift the 2-PDS limit (C_agendas dropped-rulings note), so the placement itself is what is asserted |
| C_agendas/imperial-arbiter/1 | test_arbiter_owner_chooses_which_of_their_cards_swaps | new | offer view: own-card options {2,4}, targets {1\|p2, 3\|p3} |
| C_agendas/imperial-arbiter/2 | test_arbiter_law_stays_and_works_once_per_strategy_phase | new | law stays after use; second fire in the phase offers nothing |
| C_agendas/imperial-arbiter/3 | test_arbiter_overpaying_with_a_rich_planet_and_the_spend_cap | new | declared 1 paid with influence-3 planet is legal; swap initiative 3 at declared 1 rejected |
| C_agendas/incentive-program/1 | tests.test_pax_agendas_0::test_incentive_program_scores | existing, covered-by-flow proposal | companions: test_incentive_program_top_voter_draws_instead (choice to draw), test_incentive_program (cannot pay -> draws, no choice) |
| C_agendas/incentive-program/2 | test_incentive_program_scoring_pays_normally_in_the_agenda_phase | new | Amass Wealth scored in agenda phase; all components paid (20 TG -> 8) |
| C_agendas/ixthian-artifact/1 | test_ixthian_research_prerequisites_first_technology_counts | new | via `agendas_directives.research_chosen` (the artifact offer handler) under the PAX registry |
| C_agendas/ixthian-artifact/2 | test_ixthian_research_specialty_skip_planet_readies | new | specialty skip in agenda research; planet readies at agenda end |
| C_agendas/ixthian-artifact/3 | test_ixthian_research_aida_skip_does_not_ready | new | AIDA skip on a unit upgrade in agenda research; AIDA stays exhausted |
| C_agendas/ixthian-artifact/4 | test_ixthian_disaster_neighbour_losses_all_at_once | new | <=3 units all destroyed, 5 units lose exactly 3 |
| C_agendas/ixthian-artifact/5 | (same test) | new | Mecatol + both neighbours resolved within the single confirm_outcome |
| C_agendas/ixthian-artifact/6 | test_ixthian_quantum_adds_no_mecatol_neighbours_hil_colish_ones_do | new | Hil Colish delta (via `state_grid.grid_from_state`) makes Creuss Gate + home neighbours; alpha cruiser survives |
| C_agendas/ixthian-artifact/7 | — | not-engine proposal | "heresy" is flavour: voting Against / attaching the artifact is the card's legitimate Against path; no heresy mechanic in the card text or engine |
| C_agendas/judicial-abolishment/1 | test_judicial_abolishment_offer_only_when_speaker_can_pay_and_a_law_is_in_play | new | offer for speaker only when 6 influence payable and a law in play; both negatives checked |
| C_agendas/judicial-abolishment/2 | tests.test_pax_agendas_1::test_judicial_abolishment_resolves_the_law_in_its_own_tally | existing, covered-by-flow proposal | companion: test_judicial_abolishment_against (top Against voter chooses the outcome) |
| C_agendas/judicial-abolishment/3 | test_judicial_abolishment_non_laws_return_to_the_bottom_and_give_up_notes | new | passed-over non-laws end at the deck bottom; no-law search stops with an `agendas:abolishment` note |
| C_agendas/minister-of-antiquities/1 | test_minister_antiquities_relic_without_meeting_an_objective | new | relic drawn with no revealed objective, and with an unmet revealed one; no home planets held |
| C_agendas/minister-of-antiquities/2 | test_minister_antiquities_incentive_relic_still_draws_the_cards | new | take=relic at 0 TG: relic + 2 action cards, no VP |
| C_agendas/minister-of-antiquities/3 | test_minister_antiquities_free_imperial_secondary | new | PaxCardCase official-vs-PAX Imperial secondary, token-free |
| C_agendas/minister-of-commerce/1 | test_minister_commerce_replenish_triggers_once_fixed_gain_never | new | spy on `economy.gain_trade_goods`: fixed gain -> no trigger; replenish -> [2] |
| C_agendas/minister-of-commerce/2 | test_minister_commerce_pays_even_at_full_commodities | new | commodities already at value: still gains [2] |
| C_agendas/minister-of-commerce/3 | (same test as /1) | new | both neighbours arrive as one gain of 2, never [1, 1] |
| C_agendas/minister-of-policy/1 | test_minister_policy_deal_replaces_the_draw_and_extra_draws_follow | new | pool of players+1, owner keeps 2, one each to others; Neural Motivator player draws the extra card after |

For the orchestrator's status-file edit: delete the 36 `new`/decorated points
above as cited by tests in `tests/test_pax_agendas_2.py`; add `covered-by-flow`
entries for enforced-travel-ban/5, homeland-defense-act/1, incentive-program/1,
judicial-abolishment/2 naming the tests in the table; add a `not-engine` entry
for ixthian-artifact/7 (flavour point, no engine path).

### Findings

None. No point needed an `xfail(strict=True)` and no production fix was required.
Two interpretation notes, both settled by the corpus text rather than code:
Homeland Defense Act /2 asserts the offer on a placement of 2 PDS (the PAX card
does not lift the two-PDS limit, per the C_agendas "Official rulings dropped"
note), and Imperial Arbiter /3's cap is the declared-and-spent influence, which
is exactly what the rejection at declared 1 proves.

### Anti-vacuity

No production change shipped (tests only). To prove the new tests bite, the two
PAX hooks in `src/core/hooks/agendas_pax_3.py` were temporarily disabled by
editing that file (early `return frozenset()` in `travel_ban_blocked`, early
`return 0` in `sanctions_limit`), the new tests were run, and both edits were
then reversed exactly with the edit tool (`git diff` on the file is empty):

- failing run (hooks disabled): `5 failed, 1 passed` — e.g.
  `test_executive_sanctions_neural_motivator_stacks_on_the_new_baseline`:
  `assert 9 == 7` (hand_limit.action_card_limit returned the unmodified 9), and
  the four travel-ban tests failed on their `route_error is not None` asserts.
  (`test_travel_ban_keeps_space_cannon_and_neighbours...` stayed green: its
  clauses are about the ban *not* blocking those paths, so doorway-off is the
  passing direction there.)
- green run (restored): full QA below, 62 passed.

### QA

- `uv run pytest -q tests/test_pax_agendas_2.py tests/test_pax_ruling_coverage.py`
  -> 62 passed (the guard is already green with the new `@pax_ruling` marks
  coexisting with the still-`todo` status entries the orchestrator will delete).
- `uv run ruff check tests/test_pax_agendas_2.py` -> all checks passed.
- `uv run mypy tests/test_pax_agendas_2.py` -> success, no issues.
- Skipped: nothing in the ticket's QA list. No other suites were run (scope is
  this one test file; the coverage guard above imports every test module
  carrying `@pax_ruling`, which exercised collection across the tree).

### Attempt 2

Reviewer CHANGES_REQUESTED addressed in `tests/test_pax_agendas_2.py` only:

1. SHOULD_FIX (galactic-crisis-pact/6): `test_crisis_card_held_by_political_stability_is_electable`
   rewritten — it now elects "1" with Leadership PS-held by p1, asserts the hold is
   intact at reveal, that the STRATEGY_SECONDARY window for initiative 1 queues p1,
   passes p2/p3, and resolves p1's Leadership secondary (tactical token gained).
   Anti-vacuity (holder setup removed by editing the test, run, then restored):
   fails at `assert state.players["p1"].strategy_cards == [1]` with `assert [] == [1]`;
   green again after restore.
2. NIT (fleet-regulations/1): the test now answers the FLEET_POOL window via
   `fleet_pool.resolve_fleet_pool(..., {"dreadnought": 1})` and asserts the system
   holds exactly 5 dreadnoughts afterwards and the window closed.
3. NIT (_travel_state): default is now explicit —
   `laws if laws is not None else {"travel_ban": "for"}` — so `laws={}` is honoured.

QA (attempt 2): `uv run pytest -q tests/test_pax_agendas_2.py tests/test_pax_ruling_coverage.py`
-> 62 passed; `uv run ruff check tests/test_pax_agendas_2.py` -> clean;
`uv run mypy tests/test_pax_agendas_2.py` -> clean. Nothing skipped.
