---
id: T-0397
title: PAX rulings W3-AB-1: R_absol_rules all sections get tests (19 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/R_absol_rules.md`, headings all sections, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 19 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-AB-1 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `R_absol_rules/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/R_absol_rules.md` and the card text in `assets/data/**`;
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

1. `+tests/rulings_general/test_rulings_pax_absol_rules.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_pax_absol_rules.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/rulings_general/test_rulings_pax_absol_rules.py
uv run mypy tests/rulings_general/test_rulings_pax_absol_rules.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount: all 19 `R_absol_rules/` points were `todo`, none cited. All 19 are now cited by new
body-checked tests in `tests/rulings_general/test_rulings_pax_absol_rules.py`, each on the PAX
content set through the real `core` path. No production code changed, no `xfail`s.
`tests/pax_rulings_status.json` was NOT edited (per ticket); the orchestrator deletes the 19
`todo` entries below at commit (the guard already passes with the marks in place).

| point id | test | new/existing | notes |
|---|---|---|---|
| `R_absol_rules/3-action-phase/1` | `test_cannot_pass_until_every_strategy_card_is_exhausted` | new (pattern: politics_2) | 3p and 4p: 0/1 exhausted blocks pass, both allows it |
| `R_absol_rules/5-active-system/1` | `test_activation_with_an_own_token_still_spends_from_the_tactics_pool` | new | Luxarch activation: tactics 2->1, reinforcements 3->4, no second token; without the relic it raises |
| `R_absol_rules/8-agenda-phase/1` | `test_emergency_sessions_resolve_one_at_a_time_after_the_second_agenda` | new | 2 copies -> `agendas_this_phase == 4`, agendas 3 and 4 run after the second, then COMPLETE and both copies discarded |
| `R_absol_rules/8-agenda-phase/2` | `test_abstaining_casts_no_votes_but_the_outcome_still_affects_the_abstainer` | new | Revolution "For": abstainer casts nothing (totals count only p1) yet returns its top technology |
| `R_absol_rules/8-agenda-phase/3` | `test_no_votes_or_cannot_vote_is_not_abstaining_and_not_counted` | new | planet-less and blocked players excluded by `counted_voters` |
| `R_absol_rules/8-agenda-phase/4` | `test_all_abstain_makes_the_speaker_the_top_voter` | new | deemed record `{"against": "p2"}` and the speaker's TG actually double (Economic Equality) |
| `R_absol_rules/8-agenda-phase/5` | same test as /3 | new | `counted_voters == ["p1", "p2"]` / `["p3", "p2"]` |
| `R_absol_rules/8-agenda-phase/6` | `test_vote_despite_being_unable_counts_only_if_the_effect_is_used` | new | Political Secret used -> counted voter; unused -> `max_votes == 0`, not counted |
| `R_absol_rules/8-agenda-phase/7` | `test_a_tie_for_an_effect_is_broken_by_the_speaker` | new | speaker asked, picks the non-first tied leader, `other_top_voter_for` reads the pick |
| `R_absol_rules/8-agenda-phase/8` | `test_the_speaker_performs_an_action_nobody_voted_for` | new | `top_voter("for") == speaker` when all voted Against; concretely the Secret note goes to the speaker |
| `R_absol_rules/8-agenda-phase/9` | `test_exhausting_a_strategy_card_returns_its_trade_goods_first` | new | Clandestine "Against": TG back to supply (holder gains nothing), card exhausted; return-then-exhaust is one atomic central call, so only the final state is observable |
| `R_absol_rules/73-relics/1` | `test_relic_units_are_additional_and_deploy_as_the_card_says` | new | Plenary deploys on activation, Tyrant at turn end; normal spacedock/destroyer untouched. "Unused colour" sub-clause: see Findings |
| `R_absol_rules/81-status-phase/1` | `test_status_phase_readies_exhausted_pool_strategy_cards` | new | pool marker readied in `finalize_status` with planets/cards |
| `R_absol_rules/84-strategy-phase/1` | `test_an_exhausted_pool_card_may_be_chosen_but_not_played` | new | pickable, keeps initiative in turn order, strategic action raises "already played" |
| `R_absol_rules/84-strategy-phase/2` | `test_no_trade_good_lands_on_an_exhausted_unchosen_card` | new | exhausted unchosen 7 gets 0, ready unchosen 8 gets 1 (plus no-marker contrast) |
| `R_absol_rules/agenda-phase/1` | same test as 8/3 | new | FAQ restatement of 8.14b/8.16a |
| `R_absol_rules/agenda-phase/2` | tests for 8/4 and 8/7 | new | tie clause by the 8/7 test; nobody-voted clause by the 8/4 test |
| `R_absol_rules/agenda-phase/3` | tests for 84/1 and 84/2 | new | FAQ restatement |
| `R_absol_rules/agenda-phase/4` | same test as 81/1 | new | FAQ restatement |

Changed files: `tests/rulings_general/test_rulings_pax_absol_rules.py` (new), this ticket.
Agenda scenarios reuse the helpers of `tests/test_pax_agendas_0.py` / `_4.py` (established
pattern); assertions are the Absol clauses. Existing tests already proved several clauses under
`C_agendas/agendas/*` citations; body-checked against this ticket's wording and re-proved here on
PAX rather than cited second-hand, since only the new file is in scope.

### Findings

- `73-relics/1`, "unused colour" sub-clause: the engine has no coloured-piece stock
  (reinforcements are per-player unit counts), so that sub-clause has no engine path to assert.
  The test proves the addition and card-declared deploy clauses; proposed `not-engine` for the
  colour sub-clause only, for the director to record when deleting the `todo` entry.
- `8/3` interpretation (already codified by `C_agendas/agendas/2`): a planet-less player who
  abstains IS recorded in `agenda.abstained`, but `counted_voters` - the read behind every
  "all players voted X" clause - excludes them. The new test asserts exactly that model.
- No code defects found: every scenario passed on first run; no local fixes, no `xfail`s.

### Anti-vacuity

Each production mechanism was temporarily disabled with an edit-tool hunk (restored immediately,
verified with an empty `git diff` on all touched `src/core` files), the named test failed, then
the file was restored and the suite ran green (19 passed, below).

- `turn_flow.pass_turn` guard -> `False`: `test_cannot_pass...` - "DID NOT RAISE ValueError" (new file line 118).
- `tactical` Luxarch branch -> `False`: `test_activation_with_an_own_token...` - `assert 3 == 4` on `cc_reinf` (line 184).
- `agenda_phase.agendas_this_phase` extra -> 0: `test_emergency_sessions...` - `assert 2 == 4` (line 209).
- `agenda_phase.abstain` append removed: `test_abstaining_casts_no_votes...` - `ValueError: It is not p1's turn to vote (now: p3)`.
- `agenda_phase.counted_voters` counts every abstainer: both `test_no_votes_or_cannot_vote...` (`['p3','p1','p2'] == ['p1','p2']`, line 297) and `test_vote_despite_being_unable...` (`'p1' not in [...]`, line 373) failed.
- `agenda_phase._resolve` deemed-top-voter block -> `False`: `test_all_abstain_makes_the_speaker_the_top_voter` - `assert {} == {'against': 'p2'}` (line 326).
- `agenda_tally._speaker_for_skipped_outcome` -> `return None`: `test_the_speaker_performs_an_action_nobody_voted_for` - `assert None == 'p2'` (line 428).
- `agenda_tally.tie_questions` tie threshold inverted: `test_a_tie_for_an_effect_is_broken_by_the_speaker` - `assert [] == [['p3', 'p2']]` (line 408).
- `exhaust._return_card_trade_goods` -> `if False`: `test_exhausting_a_strategy_card_returns_its_trade_goods_first` - `assert 3 == 0` (line 462).
- `status_phase.finalize_status` pool-ready line removed: `test_status_phase_readies...` - `assert [7] == []` (line 565).
- `exhaust.take_pool_strategy_card` -> early `return`: `test_an_exhausted_pool_card_may_be_chosen_but_not_played` - `assert [] == [3]` (line 585).
- `strategy_phase._place_unpicked_tg` exhausted-skip -> `if False`: `test_no_trade_good_lands...` - `assert 1 == 0` (line 609).
- `hooks/relics_pax_b.plenary_deploy` placement -> `pass`: `test_relic_units_are_additional...` - `KeyError: 'hercalor'` (line 520, the deploy assertion's planet entry).
- Restored run: `uv run pytest -q tests/rulings_general/test_rulings_pax_absol_rules.py tests/test_pax_ruling_coverage.py` -> 19 passed.

### QA

- `uv run pytest -q tests/rulings_general/test_rulings_pax_absol_rules.py tests/test_pax_ruling_coverage.py` -> 19 passed.
- `uv run ruff check tests/rulings_general/test_rulings_pax_absol_rules.py` -> no issues.
- `uv run mypy tests/rulings_general/test_rulings_pax_absol_rules.py` -> no issues.
- Skipped: none of the ticket QA. Full suite not run - test-only change in the ticket's file, plus the guard above.
- `tests/pax_rulings_status.json` untouched (orchestrator deletes the 19 `todo` entries listed in the table).

### Attempt 2

Reviewer SHOULD_FIX accepted: the attempt-1 test citing `8-agenda-phase/3` asserted only
`counted_voters`/`max_votes` (the 8.16a counted half), not 8.14b itself. `agenda_phase.abstain`
(`src/core/agenda_phase.py:1087`) appends a no-vote player to `agenda.abstained`, which
`agendas_pax_4._abstainers` (revolution_for) and `agendas_pax_1.constitution_against` read
directly - so an unable player still receives abstainer effects. Rewritten in
`tests/rulings_general/test_rulings_pax_absol_rules.py`; no production files touched
(`agenda_phase`/`agendas_pax_1`/`agendas_pax_4` verified clean in `git status`).

- `R_absol_rules/8-agenda-phase/3` + `R_absol_rules/agenda-phase/1` ->
  `test_a_no_votes_player_is_not_an_abstainer_for_outcome_effects`, now
  `@pytest.mark.xfail(strict=True)` with that precise reason. It asserts the clause itself:
  an able-abstainer control IS affected by Revolution "For"; a planet-less abstainer (max
  votes 0) must keep its technologies and not be in `agenda.abstained`; likewise a holder
  who abstains without using Political Secret. **It fails today**, so the `todo` entries for
  these two ids STAY (orchestrator: delete the other 17, keep 8/3 and agenda-phase/1).
- `R_absol_rules/8-agenda-phase/5` split into its own passing test
  `test_a_player_who_cannot_vote_is_not_counted_among_the_voting_players` (`counted_voters`
  assertions only; the blocked branch still proves "not in abstained" today).
- The Political Secret test (8/6) keeps its passing counted-half assertions; its unused-half
  abstainer-effect assertion now lives in the xfail test above (pointer comment added).
  This supersedes the attempt-1 table rows for 8/3, 8/5 and agenda-phase/1 and the
  "no xfails / no code defects" finding.

Anti-vacuity (attempt 2): `--runxfail` on the xfail test fails exactly at the clause -
after the able-abstainer control passes - at line 372,
`assert state.players["p3"].technologies == ["gd", "amd"]` got `['amd']`
(the planet-less player's `gd` was returned by the abstainer effect). No production edit was
made this attempt (reviewer: do not fix those files here). The split 8/5 test keeps the
attempt-1 `counted_voters` mutation proof (identical assertions failed there).

QA attempt 2:

- `uv run pytest -q tests/rulings_general/test_rulings_pax_absol_rules.py tests/test_pax_ruling_coverage.py`
  -> 19 passed, 1 xfailed (the strict xfail above; guard still resolves all 19 marks).
- `uv run ruff check tests/rulings_general/test_rulings_pax_absol_rules.py` -> no issues.
- `uv run mypy tests/rulings_general/test_rulings_pax_absol_rules.py` -> no issues.
