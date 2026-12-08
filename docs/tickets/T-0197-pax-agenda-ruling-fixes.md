---
id: T-0197
title: PAX agenda ruling fixes - Affirmation, Research Grant, Mutiny, Arms Reduction
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Four Absol agendas resolve the way our rulings say: Affirmation of Divine Right "Against" still lets the Imperial
player on Mecatol Rex draw a secret objective; Research Grant Reallocation is a normal research; Mutiny counts only
real voters; Arms Reduction "Against" places ships even without a research.

## Context

- Rulings: `docs/rules_pax/C_agendas.md` - `## Affirmation of Divine Right` ([A] absol-faq: the secret objective
  is still drawn; supersedes the T-0126 decision), `## Research Grant Reallocation` ([A] tirules
  `R_technology.md`: research requires prerequisites, usual skips, no cost; supersedes T-0122 "free gain"),
  `## Mutiny`, `## Arms Reduction` ([U] user 2026-12-07: places 1 dreadnought or 2 cruisers even without research).
- Engine gaps: `src/core/strategy_cards/imperial.py:76-90` (blocked branch grants nothing),
  `src/core/hooks/agendas_pax.py:524-551` (`:535` free grant), `src/core/hooks/agendas_pax_1.py:979` (Mutiny compares
  against every player), `src/core/hooks/agendas_pax_1.py:481-490`, `:503-510`, `:552-557` (placement chained to
  research).
- Lane A, after T-0189 (shares `agendas_pax.py`).

## Steps

1. Imperial: when the Mecatol point is blocked, the primary draws a secret objective (same path as without
   Mecatol); `mecatolVPBlocked` stays.
2. Research Grant: the elected player researches through `technology.plan_research`/`apply_research` with skips
   (`technology.skip_choices`), no resource cost; the other top voter's 2 TG per prerequisite stays.
3. Mutiny: "all players voted For" = every player who cast votes or abstained, never players unable to vote.
4. Arms Reduction Against: the placement is its own step after an optional research.
5. Tests: units in `tests/test_pax_agendas_0.py` / `test_pax_agendas_1.py`; an API flow per card in
   `tests/factions/test_flows_absol.py`; R51 §51.10/§51.11 lines corrected.

## Done when

- The four behaviours match the rulings; tests green; R51 updated.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_0.py tests/test_pax_agendas_1.py tests/factions/test_flows_absol.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/strategy_cards/imperial.py src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_1.py
uv run mypy src/core/strategy_cards/imperial.py src/core/hooks/agendas_pax.py src/core/hooks/agendas_pax_1.py
```

## Out of scope

- The ministers and partial cards (T-0198), `frontend/**`.

## Result

status: done. All four rulings implemented; ticket QA green.

### Changed files

- `src/core/strategy_cards/imperial.py` - a blocked Mecatol Rex point (`_mecatol_point_blocked`)
  no longer stops the primary: it draws the secret objective (`draw_secret`, `give_back` counts),
  `will_draw` reports the draw, `mecatolVPBlocked` stays.
- `src/core/agenda_phase.py` - ONE base-vote model: `VoteSources` + `vote_sources` (usable planets,
  a Political Secret giver's planets, trade goods/commodities as votes, Representative Government
  flags), `votes_cast` (the ballot formula) and `max_votes` (what the player could cast). `cast_vote`
  validates and counts through them; `counted_voters` = voted + abstained with `max_votes > 0`.
- `src/core/hooks/agendas_pax.py` - Research Grant Allocation: `research_offer.research_input`
  (cost 0) + `research_offer.resolve` (prerequisites, specialty/AIDA skips, no payment); faction
  technologies stay out; paid skips (Inheritance Systems) are hidden from the form and rejected in
  the handler, and a technology only such a skip could unlock is locked; the free research may be
  declined (no technology) so every generated form answer is legal.
- `src/core/hooks/agendas_pax_1.py` - Mutiny uses `counted_voters`; Arms Reduction research lists
  only unit upgrades the voter can actually research (`plan_with_skips` with its free skips), is a
  real "may" (min-0 answer), and the placement is its own step, fired after the research and also
  directly when no research offer exists.
- `tests/test_pax_agendas_0.py` - updated grant test (specialty skip, no cost), new Imperial
  primary test, grant-decline test, paid-skip test.
- `tests/test_pax_agendas_1.py` - new Mutiny unanimity tests (voteless abstainer, Executive Order
  trade-good voter), two Arms Reduction placement tests (no unit upgrade / research skipped), a
  legal-research-offer test, updated the research-and-place case answer.
- `tests/test_pax_agendas_4.py` - the existing Affirmation test now expects the drawn secret.
- `tests/factions/test_flows_absol.py` - one API flow per card: Imperial primary with Affirmation
  Against, Research Grant (422 on an unmet prerequisite, free research, other top voter buys it),
  Mutiny unanimity with a voteless abstainer, Arms Reduction placement after a skipped research
  (only `cv2` offered). Two one-line fixes in other lanes' hunks here (missing `typing.Any` import,
  a wrapped docstring) keep ruff green on the shared file.
- `docs/rules/R51.md` - §51.7 Research Grant (research, paid skip, assumption), §51.8 "May" offers /
  Arms Reduction / Mutiny, §51.11 Affirmation corrected.
- `docs/rules_pax/C_agendas.md` - the four fixed "Implementation gaps" bullets removed (only mine);
  Research Grant gains the paid-skip ruling and the ⚠️ ASSUMPTION bullet for the decline.

### QA

- `uv run pytest -q tests/test_pax_agendas_0.py tests/test_pax_agendas_1.py
  tests/factions/test_flows_absol.py tests/test_activity.py tests/test_tickets.py` - **195 passed**
- `uv run ruff check` on the four core files and the four touched test files - no issues.
- `uv run mypy` on the same eight files - success.
- Extra: `test_pax_agendas_2..4`, `test_agenda_phase`, `test_agenda_effects`, `test_agenda_tally`,
  `test_flows_agenda`, `test_strategy_diplomacy_politics_imperial`, the `rulings_general`
  agenda/politics/agenda-phase files, `test_web_points`, `test_web_data`, `test_flow_coverage` -
  **451 passed**.

### Anti-vacuity

Each production change was reverted, the new tests re-run (failure captured), then restored.

1. Imperial draw (`imperial.py`, the blocked branch's `draw_secret` removed):
   - `test_imperial_primary_draws_a_secret_when_the_mecatol_point_is_blocked`:
     `assert blocked.players["p1"].private.secret_objectives == ["s1"]` -> `assert [] == ['s1']`.
   - `test_imperial_primary_draws_a_secret_with_affirmation_against` (API):
     `assert len(after["private"]["secret_objectives"]) == before + 1` -> `assert 1 == (1 + 1)`.
   - Restored: both pass.

2. Research Grant (`grant_reallocation` handler back to `technology.grant_technology`):
   - `test_research_grant_allocation`: `assert _grant_skip_planet(run.after) in
     run.after.players["p1"].exhausted_planets` -> `assert 'andeara' in ['accoen']`.
   - `test_research_grant_researches_normally` (API): `assert bad.status_code == 422` ->
     `assert 200 == 422`.
   - Decline guard (`if tech_id is None` back to `raise ValueError`):
     `test_research_grant_may_decline_the_free_research` -> `ValueError: Choose a non-faction
     technology to research.`
   - Restored: all three pass.

3. Mutiny (`len(state.players)` instead of `counted_voters`):
   - `test_mutiny_for_unanimity_ignores_a_player_who_could_not_vote`:
     `assert out.players["p1"].victory_points == 2` -> `assert 1 == 2`.
   - `test_mutiny_unanimity_counts_only_players_who_voted_or_abstained` (API):
     `assert state["players"][flow.me]["victory_points"] == before + 2` -> `assert 1 == (0 + 2)`.
   - Restored: both pass.

4. Arms Reduction (early `return` on no technology + no direct placement fallback):
   - `test_arms_reduction_places_ships_when_the_research_is_skipped`:
     `assert len(offers) == 1 and "place" in offers[0].label.lower()` -> `assert (0 == 1)`.
   - `test_arms_reduction_places_ships_without_a_unit_upgrade_to_research`: same assertion, 0 offers.
   - `test_arms_reduction_against_places_ships_without_research` (API):
     `Flow.offer("place the ships")` -> `AssertionError: No offer 'place the ships' for p1: []`.
   - Restored: all pass.

5. Shared base-vote model (`counted_voters` reverted to its own-planets-only body):
   - `test_mutiny_for_unanimity_counts_an_abstainer_who_could_vote_trade_goods`:
     `assert out.players["p3"].victory_points == 0` -> `assert 1 == 0` (the unanimous point went to
     the Executive Order "speaker" because the trade-good voter was not counted).
   - Restored: passes.

6. Arms Reduction research list (`_unit_upgrades` reverted to "every unit upgrade not owned"):
   - `test_arms_reduction_research_offers_only_legal_upgrades`:
     `assert not set(offered) & set(illegal)` -> 8 unresearchable upgrades offered.
   - `test_arms_reduction_against_places_ships_without_research` (API):
     `assert offered == ["cv2"]` -> `Left contains 8 more items, first extra item: 'cr2'`.
   - Restored: both pass.

7. Research Grant paid skip (form keeps `paid_skips`, handler guard removed):
   - `test_research_grant_cannot_pay_for_a_prerequisite_skip`:
     `assert view["paid_skips"] == []` -> `assert [{'card': 'is', ..., 'cost': 2}] == []`; with the
     form fixed but the guard removed, `pytest.raises(ValueError, match="pays no resources")` ->
     `DID NOT RAISE ValueError`.
   - Restored: passes.

### Skipped checks

- `tests/engine/` (slow multi-round bot simulation, no engine file changed): not run, per
  `AGENTS.md`. The bot's generated answers were checked by hand: every
  `engine.legal.offer_param_variants` answer of the new forms (Research Grant 9/9, Arms Reduction
  research 1/1) is accepted by the engine.
- `uv run python -m src.audit.pax_coverage --write`: not needed - all four cards stay `coded`
  (`docs/PAX_COVERAGE.md`), no status change.
- `tests/test_pax_literal_guard.py` fails in this working tree only on files of another lane
  (`src/core/hooks/technologies_pax.py`, `src/core/production.py`); none of this ticket's files
  appear in the failure.

### Open questions / follow-ups

- ⚠️ ASSUMPTION for the user (Research Grant Reallocation): the card text has no "may", but the
  elected player may answer the research window with "no technology" (the form's answer for the
  bot, `engine.legal._minimal_params`); only their own free research is forfeited. Kept as is and
  marked `⚠️ ASSUMPTION` in `docs/rules_pax/C_agendas.md`; a user decision can make it mandatory.
- Research Grant "pays no resources" vs. a paid prerequisite skip: the Inheritance Systems skip is
  hidden and rejected, because its price would be a resource cost inside this research
  (`docs/rules_pax/C_agendas.md`, Research Grant Reallocation; `F_lizix.md#Inheritance Systems`).
  If the user reads "pays no resources" differently, the alternative is to let the skip charge.
- The bot sees only the "none" answer for the Arms Reduction research (`engine` only varies
  `choice` inputs, not `multi`); it skips a free unit upgrade but still places the ships. Fixing it
  means a `src/engine/legal_tactical.param_variants` change - outside this lane.
- The ticket names "§51.10/§51.11"; the corrected lines actually live in §51.7 (Research Grant),
  §51.8 (Arms Reduction, Mutiny) and §51.11 (Affirmation). All were updated.

