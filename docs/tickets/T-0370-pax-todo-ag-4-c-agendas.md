---
id: T-0370
title: PAX rulings W3-AG-4: C_agendas minister-of-exploration ... prophecy-of-ixth get tests (40 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_agendas.md`, headings `minister-of-exploration` ... `prophecy-of-ixth` (incl. Research Grant Reallocation - user ruling: may decline), that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 40 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-AG-4 in the table at `:155-189`;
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
- Depends on: T-0354.

## Steps

1. `tests/test_pax_agendas_3.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_3.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_agendas_3.py
uv run mypy tests/test_pax_agendas_3.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount first: 39 `todo` points in `C_agendas/` headings
`minister-of-exploration` ... `prophecy-of-ixth`, plus
`research-grant-reallocation/3` (the goal's "incl. Research Grant Reallocation -
user ruling: may decline") = 40 points. All 40 are now cited by a body-checked
`@pax_ruling` test in `tests/test_pax_agendas_3.py` (new tests only; no production
code changed). Verified programmatically: every one of the 40 ids is in
`marked_ids()`.

| Point id | Test (all in `tests/test_pax_agendas_3.py`) | New/existing | Notes |
|---|---|---|---|
| C_agendas/minister-of-exploration/1 | test_minister_exploration_extra_token_from_reinforcements_owner_chooses_pool | new | fleet pick: reinforcements -1, chosen pool +1; non-owner and empty-reinforcements get no offer |
| C_agendas/minister-of-exploration/2 | test_minister_exploration_explores_frontier_or_own_planet_only_when_a_target_exists | new | both frontier and own-planet options offered; frontier taken; no target -> no offer |
| C_agendas/minister-of-industry/1 | test_minister_industry_plus4_on_every_dock_including_pax_variants | new, **xfail(strict=True)** | see Findings: spacedock +4 passes, Plenary Orbital variant does not |
| C_agendas/minister-of-peace/1 | test_minister_peace_resolution_leaves_no_after_activation_window | new | after resolution: no active system, no tactical step, no SYSTEM_ACTIVATED offers left |
| C_agendas/minister-of-peace/2 | test_minister_peace_active_player_may_still_end_turn_abilities | new | TURN END fires on end_turn after the resolution |
| C_agendas/minister-of-peace/3 | test_minister_peace_owner_needs_no_units_any_other_players_unit_is_enough | new | offer with only p3's unit present; none with only the active player's units |
| C_agendas/minister-of-peace/4 | test_minister_peace_offer_needs_strategy_token_and_giveable_note_and_law_stays | new | no token / no note -> no offer; resolving spends token, transfers note, law stays |
| C_agendas/minister-of-policy/1 | test_minister_policy_deal_replaces_random_draw_and_extras_follow | new | players+1 pool, owner keeps 2, one each to others, Neural Motivator extra drawn normally |
| C_agendas/minister-of-sciences/1 | test_minister_sciences_secondary_without_command_token | new | real secondary resolution: strategic_cc unchanged, tech gained; permits scoped to owner+Technology |
| C_agendas/minister-of-sciences/2 | test_minister_sciences_no_resources_covers_both_technology_abilities | new | research_options cost 0 for both the 4-cost secondary and 6-cost primary research; non-owner pays both |
| C_agendas/minister-of-war/1 | test_minister_war_action_uses_the_turn_action_and_is_once_per_round | new | token lifted, strategy token spent, turn action consumed (actions_left 0), no second offer same round |
| C_agendas/miscount-disclosed/1 | test_miscount_single_law_only_outcome_speaker_decides_riders_playable | new | outcomes == [the law]; other outcome rejected; rider playable; tied -> speaker must pick the law |
| C_agendas/miscount-disclosed/2 | test_miscount_elected_law_stays_in_play_during_the_revote | new | law still in agenda_laws during revote and its For effect (production per cost) still applies |
| C_agendas/miscount-disclosed/3 | test_miscount_riders_resolve_then_riders_on_the_elected_law | new | Miscount rider pays 5 TG before the revote; second rider playable on the revote, pays again |
| C_agendas/miscount-disclosed/4 | test_miscount_veto_and_quash_on_the_elected_law_discard_and_replace_it | new | Veto and Xxcha Quash both playable on the revote; law discarded, agenda replaced by mutiny |
| C_agendas/miscount-disclosed/5 | test_miscount_classified_without_candidates_is_discarded_and_replaced | new | unresolvable classified discarded; next agenda (mutiny) revealed as agenda 1 |
| C_agendas/miscount-disclosed/6 | test_miscount_planets_not_readied_and_revote_keeps_second_agenda_slot | new | voted planets stay exhausted; revote is agenda_number 1, next reveal is 2 (third vote) |
| C_agendas/miscount-disclosed/7 | test_miscount_deadly_plot_after_either_vote | new | after Miscount vote: law stays, no revote; after revote vote: law discarded |
| C_agendas/miscount-disclosed/8 | test_miscount_transaction_may_be_made_again_during_the_revote | new | transacted_with cleared for the revote |
| C_agendas/miscount-disclosed/9 | test_miscount_extra_votes_go_to_the_top_miscount_voter | new | +3 extra votes (1/player) to the top Miscount voter only; swings the revote |
| C_agendas/mutiny/1 | test_mutiny_points_are_awarded_in_speaker_order | new | award spy: For paid p1 then p3 (new speaker order after p1 took the token); Against loss spy p1 |
| C_agendas/mutiny/2 | test_mutiny_unanimity_ignores_a_player_who_could_not_vote | new | voteless p3 abstains; unanimous point still paid |
| C_agendas/mutiny/3 | test_mutiny_unanimous_speaker_is_the_player_who_took_the_token | new | extra point goes to p1 (top For voter, new speaker), old speaker p2 gets only its For point |
| C_agendas/mutiny/4 | test_mutiny_other_top_against_excludes_speaker_and_empty_hand_gives_no_note | new | speaker + other top Against (p1) gain; note-less For voter loses VP and gives no note |
| C_agendas/new-constitution/1 | test_new_constitution_revealed_law_not_in_play_during_the_revote | new | revealed law absent from agenda_laws during the revote; present only after a For revote |
| C_agendas/new-constitution/2 | test_new_constitution_other_revealed_agendas_shuffle_back | new | the non-law agenda revealed while searching is back in agenda_deck |
| C_agendas/new-constitution/3 | test_new_constitution_against_giver_chooses_receiver_and_note_or_gives_none | new | giver picks receiver p2 (not p1) + note red_pc; abstainer gives; empty-handed Against voter gives none |
| C_agendas/nexus-sovereignty/1 | test_nexus_sovereignty_does_not_affect_the_creuss_player | new | ghost faction: wormhole_link_blocked False, others True |
| C_agendas/nexus-sovereignty/2 | test_nexus_sovereignty_blocks_retreat_through_nexus_wormholes | new | retreat_destinations excludes the nexus wormhole with the law, includes it without |
| C_agendas/nexus-sovereignty/3 | test_nexus_sovereignty_deep_space_cannon_and_neighbours_use_wormholes | new | PDS II in the nexus is a remote Space Cannon Offense shooter; p1/p2 remain neighbours |
| C_agendas/nexus-sovereignty/4 | test_nexus_sovereignty_mallice_controller_spends_influence_at_any_time | new | non-active Mallice controller spends influence; active player ignores for the turn only |
| C_agendas/political-censure/1 | test_political_censure_elected_player_may_play_confusing_before_resolution | new | Confusing Legal Text playable at COUNTED by the electee; changes the election |
| C_agendas/political-censure/2 | test_political_censure_via_miscount_moves_the_point_to_the_new_owner | new | previous owner 1->0 VP, new owner 0->1 VP via a Miscount revote |
| C_agendas/political-censure/3 | test_political_censure_owner_stays_silenced_during_a_revote | new | law stays in play during the revote; owner forbidden_reason set, others clear |
| C_agendas/political-censure/4 | test_political_censure_blocks_action_cards_only_and_no_self_discard | new | action cards forbidden, strategy card play starts, no optional censure hook for the owner |
| C_agendas/political-censure/5 | test_political_censure_speaker_token_gift_blocked_and_elected_speaker_passes_it | new | set_speaker(owner) is a no-op; elected speaker passes token to the other top voter |
| C_agendas/prophecy-of-ixth/1 | test_prophecy_non_production_unit_effect_does_not_return_the_card | new | place_from_reinforcements fighters keep the card; PRODUCTION_USED <2 returns it |
| C_agendas/prophecy-of-ixth/2 | test_prophecy_common_area_and_taking_it_with_four_fighters | new | law "for" (ownerless) in play; 3 fighters no offer, 4 fighters offer + take |
| C_agendas/prophecy-of-ixth/3 | test_prophecy_hit_redirection_only_while_owners_fighters_are_in_the_combat | new | {"fighter"} only for the owner, only in a system holding the owner's fighters |
| C_agendas/research-grant-reallocation/3 | test_research_grant_elected_player_may_research_nothing | new | declining: no tech, TG unchanged, no extra exhaustion, no copy offer to the other voter |

Changed files: `tests/test_pax_agendas_3.py` only (plus this ticket).
`tests/pax_rulings_status.json` was NOT edited by this ticket (it is dirty in the
tree from parallel work); the orchestrator deletes the 40 `todo` entries above
at commit time. Note `minister-of-policy/1` and `research-grant-reallocation/3`
also gained citations in parallel tickets' files (`test_pax_agendas_2.py`,
`test_pax_agendas_4.py`); the citations above are independent duplicates.

### Findings

- `C_agendas/minister-of-industry/1` — BUG (xfail(strict=True) test written):
  the Minister of Industry hook in
  `src/core/hooks/agendas_pax_2.py` (`industry_production`) grants +4 only when
  `ctx["base_type"] == "spacedock"`. The PAX dock variant Plenary Orbital
  (`plenaryorbital`, `countsAs: "spacedock"` in `assets/data/units/absol.json`,
  production 10) therefore gets no +4: `production.producers` reports
  per_unit 10 instead of 14. An ordinary spacedock correctly goes 7... (base)
  -> +4, and a non-owner's dock is correctly unaffected. The fix belongs in
  `agendas_pax_2.py` (check `is_space_dock(base_type, registry)`), which is a
  queued T-0346/T-0353 file and therefore out of scope here; the test is
  `xfail(strict=True)` so it will fail loudly once the hook is fixed until the
  marker is removed.

No `not-engine` proposals and no `covered-by-flow` proposals: every point has a
direct body-checked test above.

### Anti-vacuity

No production code was changed (tests-only ticket), so there is no production
hunk to revert; the mandatory revert-restore procedure is inapplicable to a
pure test addition. Evidence the new tests are not vacuous:

- The Industry finding test genuinely fails against current production code
  (`--runxfail`): `assert 10 == (10 + 4)` at the plenaryorbital iteration —
  `tests/test_pax_agendas_3.py:1796`.
- During development the new tests repeatedly failed on first run for real
  behavioural reasons before the assertions were corrected to the rules
  (e.g. Mutiny/3 speaker-extra going to the new speaker, Constitution/3
  needing a multi-planet Against majority, Nexus retreat requiring a real
  presence at the destination), and each was then made green against the
  unchanged production code. Several assertions are PAX-only outcomes the
  official hooks cannot produce (Prophecy common area `"for"`, Miscount
  +1-vote-per-player extra votes, War ROUND marker, Minister token pools).

### QA

- `uv run pytest -q tests/test_pax_agendas_3.py tests/test_pax_ruling_coverage.py`
  -> **90 passed, 1 xfailed** (the Industry finding).
- `uv run ruff check tests/test_pax_agendas_3.py` -> no issues.
- `uv run mypy tests/test_pax_agendas_3.py` -> no issues.
- Skipped: none of the ticket QA. The coverage guard is green
  pre-status-edit because the `todo` entries still exist; after the
  orchestrator deletes the 40 entries listed above, the guard stays green by
  the `@pax_ruling` citations (verified via `marked_ids()` containing all 40).

Open questions: none. The Industry fix is handed to the director as a finding
above (its file is queued under T-0346/T-0353).
