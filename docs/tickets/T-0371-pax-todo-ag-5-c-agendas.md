---
id: T-0371
title: PAX rulings W3-AG-5: C_agendas public-execution ... affirmation-of-divine-right get tests (39 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_agendas.md`, headings `public-execution` ... `affirmation-of-divine-right` (incl. Search Warrant - user ruling; `test_search_warrant_every_token_holder_may_take_the_returned_secret` gets its `@pax_ruling`), that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 39 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-AG-5 in the table at `:155-189`;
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
- Depends on: T-0354; never parallel with T-0360 (same file).

## Steps

1. `tests/test_pax_agendas_4.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_agendas_4.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_agendas_4.py
uv run mypy tests/test_pax_agendas_4.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Scope kept: only `tests/test_pax_agendas_4.py` + this ticket. No production code changed.
Recount at start: 39 `todo` points in `public-execution` ... `affirmation-of-divine-right`.
Affirmation 1-5 were already cited by T-0360 tests in this file (body-checked, listed below).

| point id | test | new/existing | notes |
|---|---|---|---|
| C_agendas/public-execution/1 | tests.test_pax_agendas_4::test_pax_public_execution_crafty_takers_and_no_vote_block | new | Yssaril Crafty active (`action_card_limit is None`), hand of 9 still discarded |
| C_agendas/public-execution/2 | same test | new | `phase_blocked == []` after PAX resolution |
| C_agendas/public-execution/3 | same test | new | takers p2 (2 votes) then p3 (1); p2 takes, p3 declines, rest discarded |
| C_agendas/publicize-weapon-schematics/1 | — (not-engine proposal below) | — | physical unused-colour marker has no backend field |
| C_agendas/publicize-weapon-schematics/2 | tests.test_pax_agendas_4::test_pax_schematics_every_player_ignores_and_top_voter_gains_without_prerequisites | new | law value `cr2`; all 3 players ignore prereqs; SUSTAIN lost for cruiser |
| C_agendas/publicize-weapon-schematics/3 | same test | new | top voter p1 gains cr2 owning none of its prerequisites |
| C_agendas/rearmament-agreement/1 | tests.test_pax_agendas_4::test_rearmament_top_for_places_an_extra_mech_and_a_fleet_token | existing (+@pax_ruling) | official run: no home planet controlled -> 0 mechs placed |
| C_agendas/rearmament-agreement/2 | tests.test_pax_agendas_4::test_pax_rearmament_extra_mech_taken_from_the_board_when_reinforcements_empty | new | cap of 4 mechs on board; one taken from tokenless system 102 and placed |
| C_agendas/rearmament-agreement/3 | tests.test_pax_agendas_4::test_pax_rearmament_against_ignores_a_player_without_mechs | new | p2 (no mech) unchanged while p1's mech is replaced |
| C_agendas/rearmament-agreement/4 | existing top-for test + tests.test_pax_agendas_4::test_pax_rearmament_no_placement_no_fleet_token | existing (+@pax_ruling) + new | placed -> fleet token; "do not place" -> no token |
| C_agendas/rearmament-agreement/5 | tests.test_pax_agendas_4::test_rearmament_against_top_voter_gains_strategy_tokens | existing (+@pax_ruling) | 3 planets without ground forces -> exactly 1 strategy token (rounding down) |
| C_agendas/regulated-conscription/2 | tests.test_pax_agendas_4::test_pax_regulated_conscription_exhausts_industrial_once_next_strategy_phase | new | deferred to next strategy start; second start does not re-exhaust |
| C_agendas/representative-government/1 | tests.test_pax_agendas_4::test_pax_representative_government_zero_influence_planet_and_mecatol_extra_vote | new | 0-influence planet = 1 vote, Mecatol = 2, total 3 |
| C_agendas/representative-government/2 | tests.test_pax_agendas_4::test_pax_representative_government_shard_never_adds_votes | new | Shard gives +2 without the law, +0 with it |
| C_agendas/research-grant-reallocation/1 | tests.test_pax_agendas_4::test_pax_research_grant_normal_research_costs_no_resources | new | no-skip research refused; specialty + AIDA skips work; TG unchanged |
| C_agendas/research-grant-reallocation/3 | tests.test_pax_agendas_4::test_pax_research_grant_may_research_nothing | new | decline: no tech, no payment, no offer to the other top voter |
| C_agendas/research-grant-reallocation/4 | tests.test_pax_agendas_4::test_pax_research_grant_other_top_voter_pays_or_is_skipped | new | pays 2 TG/prereq; skipped when already owned or cannot pay |
| C_agendas/search-warrant/1 | tests.test_pax_agendas_4::test_pax_search_warrant_three_scored_draws_revealed_and_returns | new | 3 scored + draw; returned cards back in the deck |
| C_agendas/search-warrant/2 | same test | new | drawn cards in hand before the return choice (return form offers whole hand); later over-limit draw returns the drawn card |
| C_agendas/search-warrant/3 | same test | new | Drive the Debate drawn this way stays unscored (`scored_secrets` unchanged) |
| C_agendas/search-warrant/4 | tests.test_pax_agendas_4::test_pax_search_warrant_token_holder_and_the_no_other_voter_case | new | p2 holds the token; alone-elects-p1 case places no token |
| C_agendas/search-warrant/5 | — covered-by-flow proposal below | existing | agendas_3 multi-holder test (not edited here: T-0370's slice) |
| C_agendas/seed-of-an-empire/1 | tests.test_pax_agendas_4::test_pax_seed_speaker_chooses_among_the_tied_and_only_the_chosen_gains | new | most-VP and fewest-VP ties; only the chosen player gains |
| C_agendas/seed-of-an-empire/2 | tests.test_pax_agendas_4::test_pax_seed_notes_go_most_to_fewest_votes_ties_keep_vote_order | new | sole note: equal votes -> earlier voter; most votes -> that voter |
| C_agendas/shared-research/1 | tests.test_pax_agendas_4::test_pax_shared_research_token_comes_from_reinforcements_only | new | p3 with cc_reinf=0: no offer, sheet unchanged; p2's token placed |
| C_agendas/shared-research/2 | tests.test_pax_agendas_4::test_pax_shared_research_active_player_waives_anomalies_except_frontier | new | active player waives plain anomaly, not frontier-token anomaly; non-active never |
| C_agendas/swords-to-plowshares/1 | tests.test_pax_agendas_4::test_pax_swords_for_all_trade_goods_gained_together | new | spy: one gain call for p1 across two planets (Mentak Pillage once/neighbour) |
| C_agendas/swords-to-plowshares/2 | tests.test_pax_agendas_4::test_pax_swords_for_mechs_neutral_and_rounding_down | new | mechs unchanged by the For |
| C_agendas/swords-to-plowshares/3 | same test | new | neutral infantry (NEUTRAL_PLAYER_ID) untouched |
| C_agendas/swords-to-plowshares/4 | same test | new | 3 infantry lose 1, 1 infantry keeps it (rounding down) |
| C_agendas/swords-to-plowshares/5 | tests.test_pax_agendas_4::test_pax_swords_against_only_top_voter_places_on_each_planet | new | top Against voter places 1 on each of two planets; others place nothing |
| C_agendas/wormhole-research/2 | tests.test_pax_agendas_4::test_pax_wormhole_research_prerequisites_and_both_skips | new | no-skip refused; specialty skip readies at phase end; AIDA stays exhausted |
| C_agendas/wormhole-research/3 | tests.test_pax_agendas_4::test_pax_wormhole_research_against_spares_saar_floating_factory | new | Saar spacedock in space survives; cruiser beside it destroyed |
| C_agendas/wormhole-research/4 | tests.test_pax_agendas_4::test_pax_wormhole_research_against_capacity_causes | new, xfail(strict=True) | finding below |
| C_agendas/affirmation-of-divine-right/1 | tests.test_pax_agendas_4::test_affirmation_against_imperial_primary_still_draws_a_secret | existing (T-0360) | body-checked |
| C_agendas/affirmation-of-divine-right/2 | tests.test_pax_agendas_4::test_affirmation_against_keeps_the_law_with_the_custodians_token | existing (T-0360) | body-checked |
| C_agendas/affirmation-of-divine-right/3 | tests.test_pax_agendas_4::test_affirmation_discarded_gives_mecatol_its_token_and_a_point | existing (T-0360) | body-checked |
| C_agendas/affirmation-of-divine-right/4 | tests.test_pax_agendas_4::test_affirmation_mecatol_is_legendary_while_the_for_law_is_in_play | existing (T-0360) | body-checked |
| C_agendas/affirmation-of-divine-right/5 | tests.test_pax_agendas_4::test_affirmation_notes_at_the_end_of_the_strategy_phase | existing (T-0360) | body-checked |

### Status-file proposals for the orchestrator (do not edit the json here)

- DELETE the 37 `todo` entries cited above by `@pax_ruling` (incl. affirmation 1-5).
- `C_agendas/search-warrant/5`: set `covered-by-flow`, test
  `tests.test_pax_agendas_3::test_search_warrant_every_token_holder_may_take_the_returned_secret`
  (body-checked: speaker-order holders p2 then p3, untaken card passes to the next holder;
  that file belongs to T-0370, so the decorator is not added from here).
- `C_agendas/publicize-weapon-schematics/1`: set `not-engine` — reason: the unused-player-colour
  unit is a physical marker on the card; the engine has no such component field. The elected
  type is carried by the law's value (`agenda_laws["schematics"] == "cr2"`), asserted in the /2 test.

### Findings

- `C_agendas/wormhole-research/4` — **xfail(strict=True)** test
  `test_pax_wormhole_research_against_capacity_causes`. The PAX Against destruction
  (`agendas_pax_5.wh_destroy`) destroys the picked non-fighter ships but never opens the
  capacity check afterwards: fighters/infantry over capacity stay on the board (probe:
  after resolution and after `continue_agenda`, `space_units == {fighter: 2, infantry: 1}`,
  no pending CAPACITY window). The official card resolves this in
  `wormhole_research.settle` (capacity check before destruction). A fix in `agendas_pax_5`
  (open the capacity check after `destroy_units`) needs a director call because the hook
  fires DURING outcome resolution with other offers pending. The xfail test asserts the
  window opens and the excess (incl. space infantry) is removed with UnitCause.REMOVED,
  and will XPASS-fail (strict) once fixed.

### Anti-vacuity

Mutation checks (production hook edited with the edit tool, test run red, edit restored,
test run green again; final `git status` clean for the mutated files):

- `test_pax_schematics_every_player_ignores...`: `schematics_prerequisites` return forced
  to 0 in `agendas_pax_1.py` -> FAILED at the `free_prerequisite_ignores == prereqs`
  assertion (line ~2370). Restored -> passed.
- `test_rearmament_against_top_voter_gains_strategy_tokens`: `_rearm_against_tokens`
  `without // 2` -> `without` in `agendas_pax_4.py` -> FAILED at the strategy-pool
  assertion (line 1162). Restored -> passed.
- `test_pax_shared_research_token_comes_from_reinforcements_only`: both reinforcements
  guards removed in `agendas_pax_3.py` (`_shared_givers` filter + `shared_place`
  condition; either guard alone masks the other) -> FAILED `assert 2 == 1` on the
  placement offers. Restored -> passed.
- `test_pax_regulated_conscription_exhausts_industrial_once...`: `finish(...)` removed
  from `conscription_exhaust` in `agendas_pax_1.py` -> FAILED: planets exhausted again on
  the second strategy-phase start (line 2512). Restored -> passed.
- `test_pax_wormhole_research_against_capacity_causes` is itself the failing-behaviour
  proof (xfail strict): it asserts the CAPACITY window that production never opens.

### QA

- `uv run pytest -q tests/test_pax_agendas_4.py tests/test_pax_ruling_coverage.py` —
  **94 passed, 1 xfailed** (the strict xfail above; run after the parallel T-0372 builder
  restored its own temporary mutation in `agendas_pax_4.py`).
- `uv run ruff check tests/test_pax_agendas_4.py` — clean.
- `uv run mypy tests/test_pax_agendas_4.py` — clean.
- Skipped: none of the ticket QA. (Frontend QA not applicable: backend-only ticket.)

### Attempt 2

Reviewer changes (scope: this file + ticket only; status stays `review`):

1. **public-execution/3 claim corrected.** The test proved takers in most-to-least-votes
   order (what the CODE does, via `voters_ranked`, matching the card text in
   `assets/data/agendas/absol.json` `absol_execution`: "in order of most to least votes"),
   but the docstring claimed "in vote order" like the corpus. Docstring now says most-to-
   least explicitly (p3 voted first in vote order, yet p2 with 2 votes is asked first).
   **Finding for the director:** `docs/rules_pax/C_agendas.md:492` ("The takers are the
   players who voted for the elected player, in vote order, ...") contradicts the card
   text and the implementation; the corpus point should be reworded to the card text.
   Corpus not edited here.
2. **rearmament-agreement/2 strengthened.** The board now also has a candidate mech in
   system 104, which holds p1's command token; the test asserts `104|<planet>` is absent
   from `board_reinforcements.board_sources(...)` while `102|<planet>` is present (the
   `board_reinforcements.py:44` command-token filter), and that the 104 mech is untouched
   after the placement from 102. Mech counts adjusted (3 in 102 + 1 in 104 = cap 4).
3. **wormhole-research/4 xfail rebuilt.** Old board (carrier only, capacity 0 after
   destruction) had no choice, so `open_capacity_check` would force-remove without ever
   opening a window — a strict xfail would have hidden a real fix. New board: carrier +
   dreadnought (capacity 1) + fighter + infantry; destroying the carrier leaves general
   capacity 1, cargo 2, excess 1 with two valid removals (`forced_removal is None`,
   verified by probe), so a fix opens a real CAPACITY window. The test now picks the
   carrier explicitly, then asserts the CAPACITY window and removes the infantry
   (`UnitCause.REMOVED`). `--runxfail` confirms it still fails for the intended reason
   only: `assert state.pending_window is not None` (line 3304) — no capacity check is
   opened after the carrier is destroyed. **Keep `C_agendas/wormhole-research/4` as
   `todo`** (orchestrator keeps it; the strict xfail will XPASS-fail loudly when fixed).
4. **NIT search-warrant/2 (later half) strengthened** as suggested: now uses
   `secret_objectives.draw_to_hand` + `web_agenda.revealed_secrets` (mirrors
   `tests/rulings_general/test_rulings_agendas.py:207-210`) — the later drawn secret is
   public before any return choice, then discarded back into the deck.

QA (attempt 2): `uv run pytest -q tests/test_pax_agendas_4.py
tests/test_pax_ruling_coverage.py` — **94 passed, 1 xfailed**; ruff clean; mypy clean.
`src/core/agenda_phase.py` was clean (`git status` empty) throughout this attempt — the
warned-about TEMP mutation from the parallel session was not present in this run, so no
pre-existing-test breakage was hit and nothing in that file was touched.
